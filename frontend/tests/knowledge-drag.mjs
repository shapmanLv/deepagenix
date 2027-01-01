import assert from 'node:assert/strict';
import { captureDrop, collectDroppedItems, collectSelectedFiles } from '../src/knowledge/drag.js';

const fileEntry = name => ({ name, isFile: true, isDirectory: false, file: resolve => resolve({ name }) });
const directoryEntry = (name, batches) => ({ name, isFile: false, isDirectory: true, createReader: () => ({ readEntries: resolve => resolve(batches.shift() || []) }) });
const root = directoryEntry('资料', [[fileEntry('一.txt'), directoryEntry('子目录', [[fileEntry('二.txt'), directoryEntry('空目录', [[]])], []])], [fileEntry('三.txt')], []]);
const captured = captureDrop({ items: [{ kind: 'file', webkitGetAsEntry: () => root }], files: [] });
const result = await collectDroppedItems(captured);
assert.equal(result.length, 1);
assert.equal(result[0].name, '资料');
assert.deepEqual(result[0].directories, [['子目录'], ['子目录', '空目录']]);
assert.deepEqual(result[0].files.map(item => item.path), [['一.txt'], ['子目录', '二.txt'], ['三.txt']]);

const picker = collectSelectedFiles([{ name: 'a.txt', webkitRelativePath: '资料/子目录/a.txt' }, { name: 'b.txt', webkitRelativePath: '资料/子目录/b.txt' }, { name: 'loose.txt', webkitRelativePath: '' }]);
assert.deepEqual(picker[0].directories, [['子目录']]);
assert.deepEqual(picker[0].files.map(item => item.path), [['子目录', 'a.txt'], ['子目录', 'b.txt']]);
assert.equal(picker[1].name, 'loose.txt');
assert.throws(() => collectSelectedFiles([{ name: 'x', webkitRelativePath: 'root/../x' }]));
const unreadable = directoryEntry('bad', []);
unreadable.createReader = () => ({ readEntries: (_resolve, reject) => reject(new Error('denied')) });
await assert.rejects(() => collectDroppedItems([{ entry: unreadable }]), /denied/);
console.log('文件与目录拖拽遍历、分批读取和空目录验证通过');
