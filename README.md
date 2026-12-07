# Ableton Plugin Launcher

Desktop application in Python and PyQt5 with PostgreSQL for cataloging, searching, and launching audio plugins and chains.

## Project Structure
- `src/main.py` - application entry point and PyQt5 event loop
- `src/gui.py` - graphical user interface
- `src/database.py` - PostgreSQL connection and queries
- `src/scanner.py` - plugin scanning, categorization, and normalization
- `src/actions.py` - plugin and chain launch/execution actions
- `src/smart_search.py` - search and filtering logic
- `src/data/catalog.csv` - catalog data
- `quarantine/` - quarantined items
- `run_launcher.bat` - Windows launch script

## Database Configuration
Connection settings are configured via environment variables in `src/database.py`:
- `DB_HOST` default: `localhost`
- `DB_PORT` default: `5433`
- `DB_NAME` default: `vst_launcher`
- `DB_USER` default: `postgres`
- `DB_PASSWORD` default: `your_password`

## Run
Set `DB_PASSWORD` in your environment and run `run_launcher.bat` or `python src/main.py`.
