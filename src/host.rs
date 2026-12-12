//! Native Python callbacks for the Carve 0.2 extension host.
use ::carve::api::{
    self, Channel, DocumentTransform, Extension, ExtensionDeclaration, Output, RenderContext,
    Renderer, Tree,
};
use pyo3::prelude::*;
use pyo3::types::{PyAny, PyDict, PyList, PyString};
use serde_json::Value;
use std::sync::{Arc, RwLock};

type Declarations = Arc<RwLock<Vec<ExtensionDeclaration>>>;

pub(super) fn has_configured_extensions(options: &Bound<'_, PyDict>) -> bool {
    options
        .get_item("extensions")
        .ok()
        .flatten()
        .and_then(|value| {
            value
                .cast::<PyList>()
                .ok()
                .map(|items| items.iter().any(|item| item.is_instance_of::<PyDict>()))
        })
        .unwrap_or(false)
}

fn engine_error(why: impl ToString) -> api::Error {
    api::Error::option("host", why.to_string())
}

fn python_value(py: Python<'_>, value: &Value) -> PyResult<Py<PyAny>> {
    let json = py.import("json")?;
    Ok(json.call_method1("loads", (value.to_string(),))?.unbind())
}

fn json_value(value: &Bound<'_, PyAny>) -> PyResult<Value> {
    let json = value.py().import("json")?;
    let text: String = json.call_method1("dumps", (value,))?.extract()?;
    serde_json::from_str(&text).map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))
}

struct PythonRenderer {
    callback: Py<PyAny>,
    declarations: Declarations,
}
impl Renderer for PythonRenderer {
    fn render(&self, node: &api::ast::Node, _cx: &RenderContext<'_>) -> Result<Output, api::Error> {
        Python::attach(|py| {
            let declarations = self.declarations.read().map_err(engine_error)?;
            let value = callback_node_value(node, &declarations)?;
            let arg = python_value(py, &value).map_err(engine_error)?;
            let result = self.callback.call1(py, (arg,)).map_err(engine_error)?;
            if let Ok(html) = result.extract::<String>(py) {
                return Ok(Output::raw(html));
            }
            let value = json_value(result.bind(py)).map_err(engine_error)?;
            Output::from_value(&value)
        })
    }
}

fn callback_node_value(
    node: &api::ast::Node,
    known: &[ExtensionDeclaration],
) -> Result<Value, api::Error> {
    let (name, version, slots, inline) = match node {
        api::ast::Node::BlockExtension(extension) => (
            &extension.name,
            Some(&extension.version),
            extension.slots.as_ref(),
            false,
        ),
        api::ast::Node::InlineExtension(extension) => (
            &extension.name,
            extension.version.as_ref(),
            extension.slots.as_ref(),
            true,
        ),
        _ => return Err(api::Error::option("renderer", "expected extension node")),
    };
    let mut declaration = ExtensionDeclaration::new(
        name.to_string(),
        version.map_or("1", |v| v.as_ref()).to_string(),
    );
    declaration.slots = slots.map_or_else(Vec::new, |slots| {
        slots.names().map(str::to_string).collect()
    });
    let mut declarations = known.to_vec();
    if let Some(existing) = declarations
        .iter_mut()
        .find(|row| row.name == declaration.name && row.version == declaration.version)
    {
        *existing = declaration;
    } else {
        declarations.push(declaration);
    }
    let mut document = api::ast::Document::default();
    document.ast_version = "3.0".into();
    document.extensions = Some(declarations.clone());
    if inline {
        let mut paragraph = api::ast::Paragraph::default();
        paragraph.children.push(node.clone());
        document
            .children
            .push(api::ast::Node::Paragraph(Box::new(paragraph)));
    } else {
        document.children.push(node.clone());
    }
    let mut options = api::TreeReadOptions::default();
    options.extensions = &declarations;
    let tree = Tree::try_from_document(&document, &options)?;
    let value: Value = serde_json::from_str(&api::encode_tree(&tree)).map_err(engine_error)?;
    let first = value
        .get("children")
        .and_then(Value::as_array)
        .and_then(|nodes| nodes.first())
        .ok_or_else(|| api::Error::option("renderer", "missing extension node"))?;
    if inline {
        first
            .get("children")
            .and_then(Value::as_array)
            .and_then(|nodes| nodes.first())
            .cloned()
            .ok_or_else(|| api::Error::option("renderer", "missing inline extension"))
    } else {
        Ok(first.clone())
    }
}

struct PythonTransform {
    callback: Py<PyAny>,
    declarations: Declarations,
}
impl DocumentTransform for PythonTransform {
    fn transform(&self, view: Tree) -> Result<Tree, api::Error> {
        Python::attach(|py| {
            let value: Value =
                serde_json::from_str(&api::encode_tree(&view)).map_err(engine_error)?;
            let arg = python_value(py, &value).map_err(engine_error)?;
            let result = self.callback.call1(py, (arg,)).map_err(engine_error)?;
            let next = json_value(result.bind(py)).map_err(engine_error)?;
            let declarations = tree_declarations(&next)?;
            let mut options = api::TreeReadOptions::default();
            options.extensions = &declarations;
            let tree = api::decode_tree(&next.to_string(), &options)?;
            *self.declarations.write().map_err(engine_error)? = declarations;
            Ok(tree)
        })
    }
}

fn tree_declarations(value: &Value) -> Result<Vec<ExtensionDeclaration>, api::Error> {
    value.get("extensions").map_or_else(
        || Ok(Vec::new()),
        |rows| serde_json::from_value(rows.clone()).map_err(engine_error),
    )
}

fn register(
    host: &mut api::Carve,
    name: String,
    version: String,
    renderers: Vec<(Channel, PythonRenderer)>,
    transform: Option<PythonTransform>,
) -> PyResult<()> {
    let mut extension =
        Extension::new(ExtensionDeclaration::new(name, version)).with_trusted_raw(true);
    for (channel, renderer) in renderers {
        extension = extension.with_renderer(channel, renderer);
    }
    if let Some(transform) = transform {
        extension = extension.with_transform(transform);
    }
    host.register_extension(extension)
        .map_err(|e| super::CarveError::new_err(e.to_string()))
}

pub(super) fn render_host(
    py: Python<'_>,
    source: &str,
    tree: Option<&Bound<'_, PyAny>>,
    options: Option<&Bound<'_, PyDict>>,
    renderers: Option<&Bound<'_, PyDict>>,
    transforms: Option<&Bound<'_, PyList>>,
) -> PyResult<Py<PyAny>> {
    let mut host = api::Carve::new();
    let tree_value = tree.map(json_value).transpose()?;
    let known = tree_value
        .as_ref()
        .map(tree_declarations)
        .transpose()
        .map_err(|e| super::CarveError::new_err(e.to_string()))?
        .unwrap_or_default();
    let declarations = Arc::new(RwLock::new(known));
    let opts = if let Some(options) = options {
        let value = json_value(options.as_any())?;
        super::host_options::read(&value).map_err(|e| super::option_error(py, e))?
    } else {
        api::RenderOptions::default()
    };
    if let Some(options) = options {
        if let Some(standard) = options.get_item("extensions")? {
            let entries = standard
                .cast::<PyList>()
                .map_err(|_| super::option_error(py, "extensions must be a list"))?;
            for entry in entries.iter() {
                let (name, configured) = if let Ok(name) = entry.extract::<String>() {
                    (name, None)
                } else {
                    let row = entry.cast::<PyDict>().map_err(|_| {
                        super::option_error(
                            py,
                            "extension must be a name or an entry with name and options",
                        )
                    })?;
                    for (key, _) in row.iter() {
                        let key: String = key.extract()?;
                        if key != "name" && key != "options" {
                            return Err(super::option_error(
                                py,
                                format!("extension entry has unknown field {key}"),
                            ));
                        }
                    }
                    let name: String = row
                        .get_item("name")?
                        .ok_or_else(|| super::option_error(py, "extension entry needs name"))?
                        .extract()?;
                    let config = row.get_item("options")?.ok_or_else(|| {
                        super::option_error(py, format!("extension {name} needs options"))
                    })?;
                    let config = json_value(&config)?;
                    let config = config.as_object().cloned().ok_or_else(|| {
                        super::option_error(
                            py,
                            format!("extension {name} options must be an object"),
                        )
                    })?;
                    (name, Some(config))
                };
                let keyword = renderers.and_then(|items| items.get_item(&name).ok().flatten());
                let option = options.get_item("renderers")?.and_then(|value| {
                    value
                        .cast::<PyDict>()
                        .ok()
                        .and_then(|map| map.get_item(&name).ok().flatten())
                });
                let selection = keyword.or(option);
                let mut aria = false;
                let selected = if let Some(selection) = selection {
                    if selection.extract::<String>().ok().as_deref() == Some("standard") {
                        true
                    } else if let Ok(map) = selection.cast::<PyDict>() {
                        if let Some(standard) = map.get_item("standard")? {
                            if name == "carve.tabs" {
                                aria = standard
                                    .cast::<PyDict>()
                                    .ok()
                                    .and_then(|config| config.get_item("mode").ok().flatten())
                                    .and_then(|mode| mode.extract::<String>().ok())
                                    .as_deref()
                                    == Some("aria");
                            }
                            true
                        } else {
                            false
                        }
                    } else {
                        false
                    }
                } else {
                    false
                };
                if let Some(config) = configured.as_ref() {
                    super::standard_options::register(&mut host, &name, config, selected, aria)
                        .map_err(|e| super::option_error(py, e))?;
                } else {
                    let standard = name
                        .parse::<api::StandardExtension>()
                        .map_err(|e| super::option_error(py, e.to_string()))?;
                    let settings = api::StandardOptions::new()
                        .with_renderer(selected)
                        .with_tabs_mode(if aria {
                            api::extensions::TabsMode::Aria
                        } else {
                            api::extensions::TabsMode::Css
                        });
                    host.enable_standard(standard, settings)
                        .map_err(|e| super::CarveError::new_err(e.to_string()))?;
                }
            }
        }
    }
    if let Some(renderers) = renderers {
        for (name, config) in renderers.iter() {
            let name: String = name.extract()?;
            let inferred = tree_value
                .as_ref()
                .and_then(|value| value.get("extensions"))
                .and_then(Value::as_array)
                .and_then(|rows| {
                    rows.iter()
                        .find(|row| row.get("name").and_then(Value::as_str) == Some(name.as_str()))
                })
                .and_then(|row| row.get("version"))
                .and_then(Value::as_str)
                .unwrap_or("1");
            let version = if let Ok(map) = config.cast::<PyDict>() {
                map.get_item("version")?
                    .map(|value| value.extract::<String>())
                    .transpose()?
                    .unwrap_or_else(|| inferred.to_string())
            } else {
                inferred.to_string()
            };
            let mut channels: Vec<(Channel, PythonRenderer)> = Vec::new();
            if config.is_callable() {
                let callback = config.unbind();
                channels.push((
                    Channel::Interactive,
                    PythonRenderer {
                        callback: callback.clone_ref(py),
                        declarations: Arc::clone(&declarations),
                    },
                ));
                channels.push((
                    Channel::BuildTime,
                    PythonRenderer {
                        callback,
                        declarations: Arc::clone(&declarations),
                    },
                ));
            } else if let Ok(map) = config.cast::<PyDict>() {
                if map.get_item("standard")?.is_some() {
                    continue;
                }
                for (channel, callback) in map.iter() {
                    if channel.extract::<String>()? == "version" {
                        continue;
                    }
                    if !callback.is_callable() {
                        return Err(super::option_error(py, "renderer must be callable"));
                    }
                    let channel: String = channel.extract()?;
                    let selected = match channel.as_str() {
                        "interactive" => Channel::Interactive,
                        "static" | "build_time" => Channel::BuildTime,
                        _ => {
                            return Err(super::option_error(
                                py,
                                "renderer channel must be interactive or static",
                            ))
                        }
                    };
                    channels.push((
                        selected,
                        PythonRenderer {
                            callback: callback.unbind(),
                            declarations: Arc::clone(&declarations),
                        },
                    ));
                }
            } else if config.is_instance_of::<PyString>() {
                let selection: String = config.extract()?;
                if selection == "standard" {
                    continue;
                }
                return Err(super::option_error(py, "renderer must be callable"));
            } else {
                return Err(super::option_error(py, "renderer must be callable"));
            }
            register(&mut host, name, version, channels, None)?;
        }
    }
    if let Some(transforms) = transforms {
        for (index, callback) in transforms.iter().enumerate() {
            if !callback.is_callable() {
                return Err(super::option_error(py, "transform must be callable"));
            }
            register(
                &mut host,
                format!("host.transform.{index}"),
                "1".into(),
                Vec::new(),
                Some(PythonTransform {
                    callback: callback.unbind(),
                    declarations: Arc::clone(&declarations),
                }),
            )?;
        }
    }
    let rendered = if tree.is_some() {
        let value = tree_value.as_ref().expect("tree value parsed");
        let known = declarations
            .read()
            .map_err(|e| super::CarveError::new_err(e.to_string()))?;
        let mut options = api::TreeReadOptions::default();
        options.extensions = &known;
        let tree = api::decode_tree(&value.to_string(), &options)
            .map_err(|e| super::CarveError::new_err(e.to_string()))?;
        host.render_tree_with_diagnostics(&tree, &opts)
    } else {
        host.render_with_diagnostics(source, &opts)
    }
    .map_err(|e| super::CarveError::new_err(e.to_string()))?;
    let response = PyDict::new(py);
    response.set_item("html", rendered.html)?;
    response.set_item(
        "diagnostics",
        python_value(
            py,
            &serde_json::to_value(rendered.diagnostics)
                .map_err(engine_error)
                .map_err(|e| super::CarveError::new_err(e.to_string()))?,
        )?,
    )?;
    response.set_item("suppressedDiagnostics", rendered.suppressed_diagnostics)?;
    Ok(response.unbind().into_any())
}
