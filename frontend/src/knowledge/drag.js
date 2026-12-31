/** Capture entries synchronously during drop; traverse them after the event ends. */
export function captureDrop(dataTransfer) {
  const items = Array.from(dataTransfer.items || []).filter(item => item.kind === 'file');
  if (!items.length) return Array.from(dataTransfer.files || [], file => ({ file }));
  return items.map(item => {
    const entry = typeof item.webkitGetAsEntry === 'function' ? item.webkitGetAsEntry() : null;
    const file = entry ? null : item.getAsFile();
    if (!entry && !file) throw new Error('无法读取拖入的项目，请使用支持文件夹拖拽的浏览器。');
    return { entry, file };
  });
}

function readBatch(reader) {
  return new Promise((resolve, reject) => reader.readEntries(resolve, reject));
}

function readFile(entry) {
  return new Promise((resolve, reject) => entry.file(resolve, reject));
}

async function walk(entry, path, result) {
  if (entry.isFile) {
    const file = await readFile(entry);
    result.files.push({ file, path: [...path, entry.name] });
    return;
  }
  if (!entry.isDirectory) throw new Error('无法读取拖入的文件或文件夹。');
  const directory = [...path, entry.name];
  result.directories.push(directory);
  const reader = entry.createReader();
  while (true) {
    const entries = await readBatch(reader);
    if (!entries.length) break;
    for (const child of entries) await walk(child, directory, result);
  }
}

/** Return one independent import per dragged item, including empty directories. */
export async function collectDroppedItems(captured) {
  const imports = [];
  for (const item of captured) {
    if (item.file) {
      imports.push({ kind: 'file', name: item.file.name, file: item.file });
    } else if (item.entry?.isFile) {
      const file = await readFile(item.entry);
      imports.push({ kind: 'file', name: item.entry.name, file });
    } else if (item.entry?.isDirectory) {
      const result = { kind: 'directory', name: item.entry.name, directories: [], files: [] };
      const reader = item.entry.createReader();
      while (true) {
        const entries = await readBatch(reader);
        if (!entries.length) break;
        for (const child of entries) await walk(child, [], result);
      }
      imports.push(result);
    } else {
      throw new Error('无法读取拖入的文件或文件夹。');
    }
  }
  return imports;
}

/** Group a directory-picker FileList by its browser-provided relative paths. */
export function collectSelectedFiles(files) {
  const imports = [];
  const directories = new Map();
  const seen = new Set();
  for (const file of files) {
    const parts = (file.webkitRelativePath || file.name).split('/');
    if (parts.some(part => !part || part === '.' || part === '..')) throw new Error('文件路径无效。');
    if (parts.length === 1) {
      imports.push({ kind: 'file', name: file.name, file });
      continue;
    }
    const root = parts[0];
    if (!directories.has(root)) {
      const result = { kind: 'directory', name: root, directories: [], files: [] };
      directories.set(root, result);
      imports.push(result);
    }
    const result = directories.get(root);
    const relative = parts.slice(1);
    for (let i = 1; i < relative.length; i++) {
      const path = relative.slice(0, i);
      const key = [root, ...path].join('/');
      if (!seen.has(key)) result.directories.push(path);
      seen.add(key);
    }
    result.files.push({ file, path: relative });
  }
  return imports;
}


// References stay stable when a conflict changes a directory's display name.
export function manifest(imports) {
  const items = [];
  for (const entry of imports) {
    const root = items.length;
    items.push({ name: entry.name, file: entry.file });
    if (entry.kind !== 'directory') continue;
    const parents = new Map([['', root]]);
    function add(path, file) {
      const parent = parents.get(path.slice(0, -1).join('/'));
      if (parent === undefined) throw new Error('无法确定文件的上级目录。');
      if (!file) parents.set(path.join('/'), items.length);
      items.push({ name: path.at(-1), parent, file });
    }
    for (const path of entry.directories) add(path);
    for (const { path, file } of entry.files) add(path, file);
  }
  if (!items.length) throw new Error('没有可上传的项目。');
  if (items.length > 10000) throw new Error('每批最多 10,000 个文件和目录，请分批上传。');
  const large = items.find(item => item.file?.size > 1024 ** 3);
  if (large) throw new Error(large.name + ' 超过单文件 1 GiB 限制。');
  return items.map(item => ({ ...item, original_name: item.name }));
}
