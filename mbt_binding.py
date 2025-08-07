import re
from typing import TypedDict, Any

class Symbol(TypedDict):
    """TypedDict for MoonBit symbols"""
    original: str
    readable: str
    address: int
    type: str
    symbol: Any

_mbt_symbols_cache: list[Symbol] = []
_mbt_symbols_map: dict[int, Symbol] = {}


class Colors:
    """ANSI color codes for terminal output"""

    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"

    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"

    BRIGHT_RED = "\033[91m"
    BRIGHT_GREEN = "\033[92m"
    BRIGHT_YELLOW = "\033[93m"
    BRIGHT_BLUE = "\033[94m"
    BRIGHT_MAGENTA = "\033[95m"
    BRIGHT_CYAN = "\033[96m"
    BRIGHT_WHITE = "\033[97m"




def colorize(text, color):
    return f"{color}{text}{Colors.RESET}"


def decode_hex_chars(text: str) -> str:

    hex_map = {
        "2d": "-",
        "2e": ".",
        "5f": "_",
        "2f": "/",
        "21": "!",
        "22": '"',
        "23": "#",
        "24": "$",
        "25": "%",
        "26": "&",
        "27": "'",
        "28": "(",
        "29": ")",
        "2a": "*",
        "2b": "+",
        "2c": ",",
        "3a": ":",
        "3b": ";",
        "3c": "<",
        "3d": "=",
        "3e": ">",
        "3f": "?",
        "40": "@",
        "5b": "[",
        "5c": "\\",
        "5d": "]",
        "5e": "^",
        "60": "`",
        "7b": "{",
        "7c": "|",
        "7d": "}",
        "7e": "~",
    }

    for hex, char in hex_map.items():
        text = text.replace(f"${hex}$", char)
    return text


def mbt_symbol_converter(symbol_name):
    if symbol_name.startswith("$$"):
        symbol_name = symbol_name[2:]

    symbol_name = decode_hex_chars(symbol_name)

    if "$$$" in symbol_name:
        # symbol_name = symbol_name.replace("$$$", " impl ")
        left, right = symbol_name.split("$$$")
        symbol_name = f"{right} impl {left}"

    pattern = r"\|([^|]*)\|"

    def replace_leading_dollar(match):
        content = match.group(1)
        replaced = re.sub(r"^\s*\$\b", "@", content)
        return f"|{replaced}|"

    symbol_name = re.sub(pattern, replace_leading_dollar, symbol_name)

    if "|@default_impl|" in symbol_name:
        left, right = symbol_name.split("|@default_impl|")
        symbol_name = f"{right} default_impl @{left}"

    symbol_name = symbol_name.replace("$$", ".")
    symbol_name = symbol_name.replace("$", "/")
    symbol_name = symbol_name.replace("|/", "|")
    if symbol_name.startswith("|"):
        return symbol_name
    return f"@{symbol_name}"


def find_mbt_symbols(debugger, command, result, internal_dict):
    global _mbt_symbols_cache, _mbt_symbols_map
    
    target = debugger.GetSelectedTarget()
    if not target:
        result.AppendMessage(colorize("No target selected", Colors.RED))
        return

    module = target.GetModuleAtIndex(0)
    if not module:
        result.AppendMessage(colorize("No module found", Colors.RED))
        return

    args = command.strip().split() if command.strip() else []
    filter_text = ""
    verbose = False

    for arg in args:
        if arg in ["-v", "--verbose"]:
            verbose = True
        else:
            filter_text = arg

    _mbt_symbols_cache = []
    _mbt_symbols_map = {}
    
    for i in range(module.GetNumSymbols()):
        symbol = module.GetSymbolAtIndex(i)
        symbol_name = symbol.GetName()

        if symbol_name and symbol_name.startswith("$$"):
            readable_name = mbt_symbol_converter(symbol_name)
            symbol_data: Symbol = {
                "original": symbol_name,
                "readable": readable_name,
                "address": symbol.GetStartAddress().GetLoadAddress(target),
                "type": symbol.GetType(),
                "symbol": symbol,
            }
            _mbt_symbols_cache.append(symbol_data)

    _mbt_symbols_cache.sort(key=lambda x: x["readable"])
    
    for idx, symbol_data in enumerate(_mbt_symbols_cache):
        _mbt_symbols_map[idx] = symbol_data

    count = 0
    for idx, sym in _mbt_symbols_map.items():
        if filter_text.lower() not in sym["readable"].lower():
            continue

        readable = sym["readable"]
        count += 1
        if "default_impl" in readable:
            left, right = readable.split("default_impl")
            colored_readable = f"{colorize(left, Colors.BRIGHT_MAGENTA)}{colorize('default_impl', Colors.BRIGHT_CYAN)}{colorize(right, Colors.BRIGHT_MAGENTA)}"

        elif "impl" in readable:
            left, right = readable.split("impl")
            colored_readable = f"{colorize(left, Colors.BRIGHT_MAGENTA)}{colorize('impl', Colors.BRIGHT_CYAN)}{colorize(right, Colors.BRIGHT_MAGENTA)}"
        elif readable.startswith("@"):
            colored_readable = colorize(readable, Colors.BRIGHT_BLUE)
        else:
            colored_readable = colorize(readable, Colors.WHITE)


        result.AppendMessage(
            f"{colorize(f'{idx:5d}:', Colors.YELLOW)} {colored_readable}"
        )

        if verbose:
            result.AppendMessage(
                f"     {colorize('Original:', Colors.DIM)} {colorize(sym['original'], Colors.DIM)}"
            )
            address_str = f"0x{sym['address']:016x}"
            result.AppendMessage(
                f"     {colorize('Address:', Colors.DIM)}  {colorize(address_str, Colors.GREEN)}"
            )

    result.AppendMessage(colorize(f"Found {count} MoonBit symbols", Colors.GREEN))


def set_mbt_breakpoint(debugger, command, result, internal_dict):
    """
    Set breakpoint on MoonBit symbol by index or name"""
    global _mbt_symbols_cache, _mbt_symbols_map
    
    if not command.strip():
        result.AppendMessage(colorize("Usage: mbt_bp <index_or_name>", Colors.YELLOW))
        result.AppendMessage("Use 'mbt_symbols' to list available symbols")
        return

    target = debugger.GetSelectedTarget()
    if not target:
        result.AppendMessage(colorize("No target selected", Colors.RED))
        return

    if not _mbt_symbols_map:
        result.AppendMessage(colorize("No MoonBit symbols found", Colors.RED))
        return

    try:
        index = int(command.strip())
        if index in _mbt_symbols_map:
            selected_symbol = _mbt_symbols_map[index]
        else:
            result.AppendMessage(
                colorize(
                    f"Index {index} out of range (0-{len(_mbt_symbols_map) - 1})",
                    Colors.RED,
                )
            )
            return
    except ValueError:
        search_term = command.strip().lower()
        matches: list[tuple[int, Symbol]] = []
        for idx, sym in _mbt_symbols_map.items():
            if search_term in sym["readable"].lower():
                matches.append((idx, sym))

        if not matches:
            result.AppendMessage(
                colorize(f"No symbol found matching '{command.strip()}'", Colors.RED)
            )
            return
        elif len(matches) == 1:
            selected_symbol = matches[0][1]
        else:
            result.AppendMessage(
                colorize(
                    f"Multiple matches found for '{command.strip()}':", Colors.YELLOW
                )
            )
            for cache_idx, match in matches:
                result.AppendMessage(
                    f"  {colorize(str(cache_idx), Colors.CYAN)}: {colorize(match['readable'], Colors.BRIGHT_BLUE)}"
                )
            result.AppendMessage(
                "Please be more specific or use index from mbt_symbols"
            )
            return

    bp = target.BreakpointCreateByName(selected_symbol["original"])
    if bp.IsValid():
        result.AppendMessage(
            colorize(
                f"✓ Breakpoint set on: {selected_symbol['readable']}",
                Colors.BRIGHT_GREEN,
            )
        )
        result.AppendMessage(
            f"Original name: {colorize(selected_symbol['original'], Colors.DIM)}"
        )
        result.AppendMessage(
            f"Breakpoint ID: {colorize(str(bp.GetID()), Colors.BRIGHT_YELLOW)}"
        )
    else:
        result.AppendMessage(
            colorize(
                f"✗ Failed to set breakpoint on: {selected_symbol['readable']}",
                Colors.RED,
            )
        )


def list_mbt_breakpoints(debugger, command, result, internal_dict):
    """
    List all breakpoints with MoonBit symbol names converted to readable format
    Usage: mbt_bps
    """
    target = debugger.GetSelectedTarget()
    if not target:
        result.AppendMessage("No target selected")
        return

    result.AppendMessage("Current breakpoints:")
    result.AppendMessage("-" * 50)

    for i in range(target.GetNumBreakpoints()):
        bp = target.GetBreakpointAtIndex(i)
        result.AppendMessage(f"Breakpoint {bp.GetID()}:")

        for j in range(bp.GetNumLocations()):
            location = bp.GetLocationAtIndex(j)
            address = location.GetAddress()
            symbol = address.GetSymbol()

            if symbol.IsValid():
                symbol_name = symbol.GetName()
                if symbol_name and symbol_name.startswith("$$"):
                    readable_name = mbt_symbol_converter(symbol_name)
                    result.AppendMessage(f"  Location {j}: {readable_name}")
                    result.AppendMessage(f"  Original:   {symbol_name}")
                else:
                    result.AppendMessage(f"  Location {j}: {symbol_name}")
            else:
                result.AppendMessage(
                    f"  Location {j}: 0x{address.GetLoadAddress(target):016x}"
                )

        result.AppendMessage("")



def __lldb_init_module(debugger, internal_dict):
    """Initialize the module when loaded into LLDB"""
    debugger.HandleCommand(
        "command script add -f mbt_binding.find_mbt_symbols mbt_symbols"
    )
    debugger.HandleCommand(
        "command script add -f mbt_binding.set_mbt_breakpoint mbt_bp"
    )
    debugger.HandleCommand(
        "command script add -f mbt_binding.list_mbt_breakpoints mbt_bps"
    )

    print(colorize("🌙 MoonBit LLDB bindings loaded!", Colors.BRIGHT_CYAN))
    print(colorize("Available commands:", Colors.BRIGHT_WHITE))
    print(
        f"  {colorize('mbt_symbols [filter] [-v|--verbose]', Colors.BRIGHT_BLUE)}  - List all MoonBit symbols"
    )
    print(f"    {colorize('filter', Colors.DIM)}: Optional text to filter symbol names")
    print(
        f"    {colorize('-v, --verbose', Colors.DIM)}: Show addresses and original names"
    )
    print(
        f"  {colorize('mbt_bp <index|name>', Colors.BRIGHT_BLUE)}   - Set breakpoint by index or name"
    )
    print(
        f"  {colorize('mbt_bps', Colors.BRIGHT_BLUE)}               - List current breakpoints"
    )