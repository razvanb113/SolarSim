import sys
import importlib.util

# Main entry point for the Solar Calculator application
# Automatically detects if GUI libraries are present and launches GUI by default
# Falls back to CLI if requested via command-line arguments or if dependencies are missing

def has_gui_dependencies() -> bool:
    """
    Checks if tkinter and matplotlib are installed and available.
    """
    # Check tkinter
    if importlib.util.find_spec("tkinter") is None:
        return False
    # Check matplotlib
    if importlib.util.find_spec("matplotlib") is None:
        return False
    return True

def main():
    # Force CLI mode via arguments
    use_cli = "--cli" in sys.argv or "-c" in sys.argv
    
    if use_cli:
        print("[System] Launching in CLI Mode...")
        from cli_app import run_cli
        run_cli()
    else:
        # Check dependencies for GUI
        if has_gui_dependencies():
            print("[System] Dependencies found. Launching GUI Dashboard...")
            try:
                from gui_app import SolarApp
                app = SolarApp()
                app.mainloop()
            except Exception as e:
                print(f"[System Error] Failed to start GUI: {e}")
                print("[System] Falling back to CLI Mode...")
                from cli_app import run_cli
                run_cli()
        else:
            print("[System] GUI dependencies missing (tkinter or matplotlib).")
            print("[System] Launching in CLI Mode. Install packages using 'pip install -r requirements.txt' for the visual dashboard.")
            print("-" * 60)
            from cli_app import run_cli
            run_cli()

if __name__ == "__main__":
    main()
