//! Native Python callbacks for the Carve 0.2 extension host.
use ::carve::api::{
    self, Channel, DocumentTransform, Extension, ExtensionDeclaration, Output, RenderContext,
    Renderer, Tree,
};
use pyo3::prelude::*;
use pyo3::types::{PyAny, PyDict, PyList, PyString};
use serde_json::{Map, Value};
use std::sync::{Arc, RwLock};

/// The declarations of the supplied tree and of each transformed one. The engine can still refuse
/// a transformed tree, and then renders the one before it.
type Declarations = Arc<RwLock<Vec<Vec<ExtensionDeclaration>>>>;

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

/// JSON nesting that reads and renders on the caller's stack, `serde_json`'s own limit.
const SHALLOW_JSON_DEPTH: usize = 127;
/// JSON nesting accepted from a renderer result. A tree of 200 nested blocks (C2-A-171) stays below it.
const RESULT_JSON_DEPTH: usize = 1024;
const DEEP_TREE_STACK: usize = 64 * 1024 * 1024;

/// Rendering recurses once per tree level, and a Python thread may have a small stack.
fn on_deep_stack<T: Send>(py: Python<'_>, run: impl FnOnce() -> T + Send) -> PyResult<T> {
    py.detach(|| {
        std::thread::scope(|scope| {
            let thread = std::thread::Builder::new()
                .stack_size(DEEP_TREE_STACK)
                .spawn_scoped(scope, run)?;
            Ok(thread
                .join()
                .unwrap_or_else(|panic| std::panic::resume_unwind(panic)))
        })
    })
}

fn python_json<'py>(py: Python<'py>, text: &str) -> PyResult<Bound<'py, PyAny>> {
    py.import("json")?.call_method1("loads", (text,))
}

pub(super) fn python_entries<'py>(
    py: Python<'py>,
    entries: &[api::Entry],
) -> PyResult<Bound<'py, PyAny>> {
    let text = serde_json::to_string(entries)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;
    python_json(py, &text)
}

fn json_text(value: &Bound<'_, PyAny>) -> PyResult<String> {
    let json = value.py().import("json")?;
    json.call_method1("dumps", (value,))?.extract()
}

fn json_value(value: &Bound<'_, PyAny>) -> PyResult<Value> {
    serde_json::from_str(&json_text(value)?)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))
}

fn json_depth(text: &str) -> usize {
    let (mut depth, mut deepest, mut in_string, mut escaped) = (0usize, 0, false, false);
    for byte in text.bytes() {
        match byte {
            _ if escaped => escaped = false,
            b'\\' if in_string => escaped = true,
            b'"' => in_string = !in_string,
            b'[' | b'{' if !in_string => {
                depth += 1;
                deepest = deepest.max(depth);
            }
            b']' | b'}' if !in_string => depth = depth.saturating_sub(1),
            _ => {}
        }
    }
    deepest
}

fn renderer_result(value: &Bound<'_, PyAny>, deep: bool) -> Result<Output, api::Error> {
    let text = json_text(value).map_err(engine_error)?;
    let limit = if deep {
        RESULT_JSON_DEPTH
    } else {
        SHALLOW_JSON_DEPTH
    };
    if json_depth(&text) > limit {
        return Err(engine_error("the renderer result is nested too deeply"));
    }
    let mut reader = serde_json::Deserializer::from_str(&text);
    reader.disable_recursion_limit();
    let value = reader
        .into_iter::<Value>()
        .next()
        .ok_or_else(|| engine_error("the renderer returned nothing"))?
        .map_err(engine_error)?;
    Output::from_value(&value)
}

struct PythonRenderer {
    callback: Py<PyAny>,
    /// Whether the render runs on the stack of [`on_deep_stack`].
    deep: bool,
    declarations: Declarations,
}
impl Renderer for PythonRenderer {
    fn render(&self, node: &api::ast::Node, _cx: &RenderContext<'_>) -> Result<Output, api::Error> {
        Python::attach(|py| {
            let declarations = self.declarations.read().map_err(engine_error)?;
            let mut arg = Err(engine_error("no declarations"));
            for known in declarations.iter().rev() {
                arg = callback_node(py, node, known);
                if arg.is_ok() {
                    break;
                }
            }
            let arg = arg?;
            let result = self.callback.call1(py, (arg,)).map_err(engine_error)?;
            if let Ok(html) = result.extract::<String>(py) {
                return Ok(Output::raw(html));
            }
            renderer_result(result.bind(py), self.deep)
        })
    }
}

fn callback_node<'py>(
    py: Python<'py>,
    node: &api::ast::Node,
    known: &[ExtensionDeclaration],
) -> Result<Bound<'py, PyAny>, api::Error> {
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
    let json = super::callback_node::document_json(node, inline, &declarations)?;
    let first = |parent: Bound<'py, PyAny>| parent.get_item("children")?.get_item(0);
    let node = python_json(py, &json).and_then(first);
    if inline { node.and_then(first) } else { node }.map_err(engine_error)
}

/// The declarations whose name and version have a registration, with the slots of the document.
fn registered(
    declared: &[ExtensionDeclaration],
    host: &[(String, String)],
) -> Vec<ExtensionDeclaration> {
    let known = |row: &&ExtensionDeclaration| {
        host.iter()
            .any(|(name, version)| *name == row.name && *version == row.version)
    };
    declared.iter().filter(known).cloned().collect()
}

struct PythonTransform {
    callback: Py<PyAny>,
    /// Name and version of the extensions registered through `renderers`.
    host: Vec<(String, String)>,
    declarations: Declarations,
}
impl DocumentTransform for PythonTransform {
    fn transform(&self, view: Tree) -> Result<Tree, api::Error> {
        Python::attach(|py| {
            let arg = python_json(py, &api::encode_tree(&view)).map_err(engine_error)?;
            let result = self.callback.call1(py, (arg,)).map_err(engine_error)?;
            let next = json_text(result.bind(py)).map_err(engine_error)?;
            let known = registered(&tree_declarations(&next), &self.host);
            let mut options = api::TreeReadOptions::default();
            options.extensions = &known;
            let tree = api::decode_tree(&next, &options)?;
            self.declarations
                .write()
                .map_err(engine_error)?
                .push(tree.document().extensions.clone().unwrap_or_default());
            Ok(tree)
        })
    }
}

/// The replacement the tree reader makes in every string (C2-A-044).
fn replace_nul(text: &str) -> String {
    text.replace('\0', "\u{fffd}")
}

#[derive(Default, serde::Deserialize)]
struct Declared {
    #[serde(default)]
    extensions: Vec<ExtensionDeclaration>,
}

#[derive(Default, serde::Deserialize)]
struct Envelope {
    document: Declared,
}

/// The declarations in the JSON of a tree, or of an envelope and its document. Each list is read
/// on its own: a malformed one gives none, and the tree reader reports its error.
fn tree_declarations(json: &str) -> Vec<ExtensionDeclaration> {
    let outer: Declared = serde_json::from_str(json).unwrap_or_default();
    let inner: Envelope = serde_json::from_str(json).unwrap_or_default();
    let mut rows = outer.extensions;
    rows.extend(inner.document.extensions);
    for row in &mut rows {
        row.version = replace_nul(&row.version);
    }
    rows
}

fn register(
    py: Python<'_>,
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
        .map_err(|e| super::engine_error(py, &e))
}

/// Whether one of the `enabled` extensions brings `name` with it (C2-X-072). Only the engine knows the members.
fn is_member(enabled: &Bound<'_, PyAny>, name: &Bound<'_, PyAny>) -> PyResult<bool> {
    let py = enabled.py();
    let renderers = PyDict::new(py);
    renderers.set_item(name, "standard")?;
    let options = PyDict::new(py);
    options.set_item("extensions", enabled)?;
    options.set_item("renderers", renderers)?;
    let request = super::request(py, "render", Some(""), Some(options))?;
    Ok(super::execute(py, &request).is_ok())
}

/// Adds the standard selections of the `renderers` argument to the ones in `options`. The
/// argument wins for a name in both.
pub(super) fn add_renderers(
    options: &Bound<'_, PyDict>,
    selected: &Bound<'_, PyDict>,
) -> PyResult<()> {
    let own = options.get_item("renderers")?;
    // Anything but a dictionary stays, for the engine to refuse.
    if selected.is_empty()
        || own
            .as_ref()
            .is_some_and(|own| !own.is_instance_of::<PyDict>())
    {
        return Ok(());
    }
    let merged = PyDict::new(options.py());
    // The argument may replace the extensions an option selection was made for.
    let enabled = options.get_item("extensions")?;
    for (name, selection) in own
        .iter()
        .flat_map(|own| own.cast::<PyDict>())
        .flat_map(|own| own.iter())
    {
        let keeps = match &enabled {
            Some(names) => names.contains(&name).unwrap_or(false) || is_member(names, &name)?,
            None => false,
        };
        if keeps {
            merged.set_item(name, selection)?;
        }
    }
    merged.update(selected.as_mapping())?;
    options.set_item("renderers", merged)
}

/// Lets the engine check the options and the standard renderer selections, so the host path
/// refuses what the JSON path refuses. Extension options stay with [`super::standard_options`].
/// Returns the selected names that `extensions` does not list, each a member of a listed extension.
fn check_options(
    options: Option<&Bound<'_, PyDict>>,
    renderers: Option<&Bound<'_, PyDict>>,
    py: Python<'_>,
) -> PyResult<Vec<String>> {
    let checked = match options {
        Some(options) => options.copy()?,
        None => PyDict::new(py),
    };
    if let Some(entries) = checked.get_item("extensions")? {
        if let Ok(entries) = entries.cast::<PyList>() {
            let names = PyList::empty(py);
            for entry in entries.iter() {
                match entry.cast::<PyDict>() {
                    // A malformed entry gets its own error where it is registered.
                    Ok(row) => {
                        if let Some(name) = row.get_item("name")? {
                            names.append(name)?;
                        }
                    }
                    Err(_) => names.append(entry)?,
                }
            }
            checked.set_item("extensions", names)?;
        }
    }
    let selected = PyDict::new(py);
    for (name, selection) in renderers.iter().flat_map(|items| items.iter()) {
        let standard = match selection.cast::<PyDict>() {
            Ok(map) => map.contains("standard")?,
            Err(_) => selection.is_instance_of::<PyString>(),
        };
        if standard {
            selected.set_item(name, selection)?;
        }
    }
    add_renderers(&checked, &selected)?;
    if checked.is_empty() {
        return Ok(Vec::new());
    }
    let listed = checked.get_item("extensions")?;
    let selections = checked.get_item("renderers")?;
    super::execute(py, &super::request(py, "render", Some(""), Some(checked))?)?;
    let mut members = Vec::new();
    if let (Some(listed), Some(selections)) = (listed, selections) {
        for name in selections.try_iter()? {
            let name = name?;
            if !listed.contains(&name)? {
                members.push(name.extract()?);
            }
        }
    }
    Ok(members)
}

/// The settings of a `standard` renderer selection as options of its extension.
/// An option the extension entry sets itself wins, and an unreadable setting changes nothing.
fn add_renderer_settings(
    name: &str,
    settings: &Bound<'_, PyDict>,
    configured: &mut Option<Map<String, Value>>,
) -> PyResult<()> {
    let accepted: &[(&str, &str)] = match name {
        "carve.codeGroup" => &[("mode", "mode")],
        "carve.smartQuotes" => &[
            ("locale", "locale"),
            ("openDoubleQuote", "open_double_quote"),
            ("closeDoubleQuote", "close_double_quote"),
            ("openSingleQuote", "open_single_quote"),
            ("closeSingleQuote", "close_single_quote"),
        ],
        _ => return Ok(()),
    };
    for (camel, snake) in accepted {
        let Some(value) = settings.get_item(camel)? else {
            continue;
        };
        let Ok(value) = value.extract::<String>() else {
            continue;
        };
        if name == "carve.codeGroup" && value != "aria" && value != "css" {
            continue;
        }
        let options = configured.get_or_insert_default();
        if !options.contains_key(*camel) && !options.contains_key(*snake) {
            options.insert((*camel).to_string(), value.into());
        }
    }
    Ok(())
}

pub(super) fn render_host(
    py: Python<'_>,
    source: &str,
    tree: Option<&Bound<'_, PyAny>>,
    options: Option<&Bound<'_, PyDict>>,
    renderers: Option<&Bound<'_, PyDict>>,
    transforms: Option<&Bound<'_, PyList>>,
    diagnostics: bool,
) -> PyResult<Py<PyAny>> {
    let mut host = api::Carve::new();
    let tree_text = tree.map(json_text).transpose()?;
    let deep = tree_text
        .as_deref()
        .is_some_and(|text| json_depth(text) > SHALLOW_JSON_DEPTH);
    let known = tree_text
        .as_deref()
        .map(tree_declarations)
        .unwrap_or_default();
    let declarations = Arc::new(RwLock::new(vec![Vec::new()]));
    let mut members = check_options(options, renderers, py)?;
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
                let (name, mut configured) = if let Ok(name) = entry.extract::<String>() {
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
                if name == "carve.tab" && configured.as_ref().is_none_or(Map::is_empty) {
                    // A member of carve.tabs, as in the engine's own option reader.
                    if selection.is_some() {
                        return Err(super::invalid_option(
                            py,
                            "renderers",
                            "option renderers: carve.tab has no standalone renderer",
                        ));
                    }
                    continue;
                }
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
                            } else if let Ok(settings) = standard.cast::<PyDict>() {
                                add_renderer_settings(&name, settings, &mut configured)?;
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
                if name == "carve.references" && members.iter().any(|name| name == "carve.cite") {
                    // `enable_standard` gives `carve.cite` a renderer only with the whole citations bundle.
                    configured.get_or_insert_default();
                }
                if let Some(config) = configured.as_ref() {
                    let given = super::standard_options::register(
                        &mut host, &name, config, selected, aria, &members,
                    )
                    .map_err(|e| super::invalid_option(py, "extensions", e))?;
                    members.retain(|name| !given.contains(name));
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
                        .map_err(|e| super::engine_error(py, &e))?;
                }
            }
        }
    }
    for name in members {
        let standard = name
            .parse::<api::StandardExtension>()
            .map_err(|e| super::option_error(py, e.to_string()))?;
        host.enable_standard(standard, api::StandardOptions::new().with_renderer(true))
            .map_err(|e| super::engine_error(py, &e))?;
    }
    let mut implemented = Vec::new();
    if let Some(renderers) = renderers {
        for (name, config) in renderers.iter() {
            let name: String = name.extract()?;
            let inferred = known
                .iter()
                .find(|row| row.name == name)
                .map_or("1", |row| row.version.as_str());
            let version = if let Ok(map) = config.cast::<PyDict>() {
                map.get_item("version")?
                    .map(|value| value.extract::<String>())
                    .transpose()?
                    .unwrap_or_else(|| inferred.to_string())
            } else {
                inferred.to_string()
            };
            let version = replace_nul(&version);
            let mut channels: Vec<(Channel, PythonRenderer)> = Vec::new();
            if config.is_callable() {
                let callback = config.unbind();
                channels.push((
                    Channel::Interactive,
                    PythonRenderer {
                        callback: callback.clone_ref(py),
                        deep,
                        declarations: Arc::clone(&declarations),
                    },
                ));
                channels.push((
                    Channel::BuildTime,
                    PythonRenderer {
                        callback,
                        deep,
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
                            deep,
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
            implemented.push((name.clone(), version.clone()));
            register(py, &mut host, name, version, channels, None)?;
        }
    }
    if let Some(transforms) = transforms {
        for (index, callback) in transforms.iter().enumerate() {
            if !callback.is_callable() {
                return Err(super::option_error(py, "transform must be callable"));
            }
            register(
                py,
                &mut host,
                format!("host.transform.{index}"),
                "1".into(),
                Vec::new(),
                Some(PythonTransform {
                    callback: callback.unbind(),
                    host: implemented.clone(),
                    declarations: Arc::clone(&declarations),
                }),
            )?;
        }
    }
    let known = registered(&known, &implemented);
    let render = || {
        let tree = tree_text
            .as_deref()
            .map(|text| {
                let mut options = api::TreeReadOptions::default();
                options.extensions = &known;
                api::decode_tree(text, &options)
            })
            .transpose()?;
        if let Some(tree) = &tree {
            let declared = tree.document().extensions.clone().unwrap_or_default();
            *declarations.write().map_err(engine_error)? = vec![declared];
        }
        if diagnostics {
            let rendered = match &tree {
                Some(tree) => host.render_tree_with_diagnostics(tree, &opts),
                None => host.render_with_diagnostics(source, &opts),
            }?;
            let record = (rendered.diagnostics, rendered.suppressed_diagnostics);
            return Ok((rendered.html, Some(record)));
        }
        // Without a record to return, a strict loss has to be an error (C2-H-130).
        let html = match &tree {
            Some(tree) => host.render_tree(tree, &opts),
            None => host.render(source, &opts),
        }?;
        Ok((html, None))
    };
    let (html, record) = if deep {
        on_deep_stack(py, render)?
    } else {
        render()
    }
    .map_err(|e: api::Error| super::engine_error(py, &e))?;
    let response = PyDict::new(py);
    response.set_item("html", html)?;
    if let Some((diagnostics, suppressed)) = record {
        response.set_item("diagnostics", python_entries(py, &diagnostics)?)?;
        response.set_item("suppressedDiagnostics", suppressed)?;
    }
    Ok(response.unbind().into_any())
}
