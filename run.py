import os
import sys
import threading

# Add the project root to the path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from ui.server import app, generate_map
from simulate import main as run_simulation

if __name__ == "__main__":
    generate_map()
    
    # Start the simulation loop in a background daemon thread
    # WERKZEUG_RUN_MAIN is checked to avoid running it twice in Flask debug mode
    if os.environ.get('WERKZEUG_RUN_MAIN') == 'true' or not app.debug:
        sim_thread = threading.Thread(target=run_simulation, daemon=True)
        sim_thread.start()
        print("Background simulation thread started.")
        
    app.run(debug=True, port=5000)
