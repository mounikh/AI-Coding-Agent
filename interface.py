# interface.py
from rich.console import Console
from rich.prompt import Prompt
from rich.panel import Panel

console = Console()

def banner():
    console.print(Panel("[bold cyan]AI Coding Agent[/bold cyan]\nType 'exit' to quit", border_style="cyan"))

def ask_user() -> str:
    return Prompt.ask("[bold green]Your request[/bold green]")

def show_tool_result(action: str, res: dict):
    if res.get("ok"):
        if "content" in res:
            console.print(Panel(res["content"][:1000], title=f"{action} result", border_style="green"))
        elif "matches" in res:
            preview = "\n".join(res["matches"][:10])
            console.print(Panel(preview, title=f"{action} matches", border_style="green"))
        elif "status" in res:
            console.print(Panel(res["status"], title="Git Status", border_style="blue"))
        elif "stdout" in res:
            console.print(Panel(res["stdout"], title="Command Output", border_style="green"))
            if res.get("stderr"):
                console.print(Panel(res["stderr"], title="Errors", border_style="red"))
    else:
        console.print(Panel(f"Error: {res.get('error')}", border_style="red"))
