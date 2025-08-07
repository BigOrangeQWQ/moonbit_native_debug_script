# MoonBit LLDB 调试扩展

这是一个专门为 MoonBit 语言设计的 LLDB 调试扩展，提供了友好的 MoonBit 符号查看和调试功能。

## 安装方法

### 方法1：自动加载（推荐）

将脚本添加到 LLDB 初始化文件中，每次启动 LLDB 时自动加载：

```bash
echo "command script import $(pwd)/mbt_binding.py" > ~/.lldbinit
```

### 方法2：手动加载

在 LLDB 会话中手动加载脚本：

```bash
(lldb) command script import /path/to/mbt_binding.py
```
## 可用命令

- `mbt_symbols [filter] [-v|--verbose]` - 列出 MoonBit 符号
- `mbt_bp <index|name>` - 设置断点
- `mbt_bps` - 查看当前断点