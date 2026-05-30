"""
Multiagent Task Simulation GUI
==============================

Usage:
------
Run directly to launch the GUI:
    python gui_simulation.py

Integration API:
----------------
This module ONLY handles the graphical interface. It does not handle movement 
or game logic. It waits for instructions via the `send_command` method.

Commands (passed as a dictionary to `gui.send_command(cmd_dict)`):
- init_world
- set_agent_position
- set_obstacle_positions
- complete_task
"""

import tkinter as tk
import time
import queue

# --- Configuration & Constants ---
CONFIG = {
    "default_rows": 15,
    "default_cols": 20,
    "cell_size": 40,
    "colors": {
        "bg_outer": "#B4B5FF",    # Light purple/blue outer background
        "bg_light": "#F6F6FF",    # Checkered light cell
        "bg_dark": "#E6E6FF",     # Checkered dark cell
        "border": "#000000",
        "agent": "#FF0000",       # Red
        "obstacle": "#0000FF",    # Blue
        "task": "#FFFF00",        # Yellow
        "completed_task": "#FFF59D"
    },
    "animation_ms": 200
}

class SimulationGUI:
    def __init__(self, root, event_callback=None):
        self.root = root
        self.root.title("Multiagent Task Simulation")
        self.root.configure(bg=CONFIG["colors"]["bg_outer"])
        self.event_callback = event_callback
        
        self.cell_size = CONFIG["cell_size"]
        self.rows = CONFIG["default_rows"]
        self.cols = CONFIG["default_cols"]
        
        self.agents = {}      
        self.obstacles = {}   
        self.tasks = {}       
        self.occupancy = {}   
        self.valid_cells = set()
        
        self.command_queue = queue.Queue()
        self.offset_x = 0
        self.offset_y = 0
        
        self.setup_ui()
        self.root.after(50, self.process_queue)
        
    def setup_ui(self):
        self.canvas = tk.Canvas(self.root, bg=CONFIG["colors"]["bg_outer"], highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.root.bind("<Configure>", self.on_resize)
        
    def on_resize(self, event):
        if self.canvas.winfo_width() > 1 and self.canvas.winfo_height() > 1:
            if hasattr(self, '_resize_timer'):
                self.root.after_cancel(self._resize_timer)
            self._resize_timer = self.root.after(100, self.redraw_all)

    def process_queue(self):
        while not self.command_queue.empty():
            cmd = self.command_queue.get()
            self.handle_command(cmd)
        self.root.after(50, self.process_queue)

    def send_command(self, cmd_dict):
        self.command_queue.put(cmd_dict)

    def handle_command(self, cmd):
        ctype = cmd.get("type")
        if ctype == "init_world":
            self.do_init_world(cmd)
        elif ctype == "set_agent_position":
            self.do_set_agent_position(cmd)
        elif ctype == "set_obstacle_positions":
            self.do_set_obstacle_positions(cmd)
        elif ctype == "complete_task":
            self.do_complete_task(cmd)
        elif ctype == "update_counter":
            self.do_update_counter(cmd)
            
    def do_init_world(self, cmd):
        self.canvas.delete("all")
        self.rows = cmd.get("rows", CONFIG["default_rows"])
        self.cols = cmd.get("cols", CONFIG["default_cols"])
        
        valid_cells_list = cmd.get("valid_cells")
        if valid_cells_list:
            self.valid_cells = set(tuple(x) for x in valid_cells_list)
        else:
            self.valid_cells = set((r, c) for r in range(self.rows) for c in range(self.cols))
            
        self.agents.clear()
        self.obstacles.clear()
        self.tasks.clear()
        self.occupancy.clear()
        
        self.redraw_all()
        
        for obs in cmd.get("obstacles", []):
            self.add_obstacle(obs["id"], obs["row"], obs["col"])
        for task in cmd.get("tasks", []):
            self.add_task(task["id"], task["row"], task["col"], task.get("priority"), task.get("has_priority"))
        for ag in cmd.get("agents", []):
            self.add_agent(ag["id"], ag["row"], ag["col"])

    def redraw_all(self):
        self.canvas.delete("grid")
        if not hasattr(self, 'valid_cells') or not self.valid_cells:
            return
            
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        
        min_r = min(r for r, c in self.valid_cells)
        max_r = max(r for r, c in self.valid_cells)
        min_c = min(c for r, c in self.valid_cells)
        max_c = max(c for r, c in self.valid_cells)
        
        grid_cols = max_c - min_c + 1
        grid_rows = max_r - min_r + 1
        
        if grid_cols <= 0 or grid_rows <= 0:
            return
            
        # Dynamically scale cell size to fit the screen with 40px padding
        padding = 40
        avail_w = max(10, cw - padding * 2)
        avail_h = max(10, ch - padding * 2)
        
        self.cell_size = min(avail_w / grid_cols, avail_h / grid_rows, 60)
        cs = self.cell_size
        
        grid_w = grid_cols * cs
        grid_h = grid_rows * cs
        
        self.offset_x = (cw - grid_w) / 2 - min_c * cs
        self.offset_y = (ch - grid_h) / 2 - min_r * cs
        
        # Draw cells
        for r, c in self.valid_cells:
            color = CONFIG["colors"]["bg_light"] if (r + c) % 2 == 0 else CONFIG["colors"]["bg_dark"]
            x1 = self.offset_x + c * cs
            y1 = self.offset_y + r * cs
            self.canvas.create_rectangle(x1, y1, x1 + cs, y1 + cs, fill=color, outline="", tags="grid")
            
            # Thick borders
            bw = 3
            bc = CONFIG["colors"]["border"]
            if (r-1, c) not in self.valid_cells:
                self.canvas.create_line(x1, y1, x1+cs, y1, fill=bc, width=bw, tags="grid")
            if (r+1, c) not in self.valid_cells:
                self.canvas.create_line(x1, y1+cs, x1+cs, y1+cs, fill=bc, width=bw, tags="grid")
            if (r, c-1) not in self.valid_cells:
                self.canvas.create_line(x1, y1, x1, y1+cs, fill=bc, width=bw, tags="grid")
            if (r, c+1) not in self.valid_cells:
                self.canvas.create_line(x1+cs, y1, x1+cs, y1+cs, fill=bc, width=bw, tags="grid")
                
        self.canvas.tag_lower("grid")

        font = ("Arial", max(6, int(cs/4)), "bold")

        for a in self.agents.values():
            self.update_item_coords(a["item"], a["row"], a["col"], 0.7)
            cx, cy = self.get_coords(a["row"], a["col"])
            self.canvas.coords(a["label"], cx, cy)
            self.canvas.itemconfig(a["label"], font=font)
            self.canvas.coords(a["counter"], cx, cy - (cs*0.7)/1.5)
            self.canvas.itemconfig(a["counter"], font=font)
            
        for o in self.obstacles.values():
            self.update_item_coords(o["item"], o["row"], o["col"], 0.6)
            
        for t in self.tasks.values():
            self.update_item_coords(t["item"], t["row"], t["col"], 0.6)
            if len(t["items"]) > 1:
                cx, cy = self.get_coords(t["row"], t["col"])
                self.canvas.coords(t["items"][1], cx, cy)
                self.canvas.itemconfig(t["items"][1], font=font)

    def get_coords(self, row, col):
        cs = self.cell_size
        cx = self.offset_x + col * cs + cs / 2.0
        cy = self.offset_y + row * cs + cs / 2.0
        return cx, cy

    def update_item_coords(self, item, row, col, scale):
        cx, cy = self.get_coords(row, col)
        size = self.cell_size * scale
        self.canvas.coords(item, cx - size/2, cy - size/2, cx + size/2, cy + size/2)

    def add_agent(self, aid, row, col):
        cx, cy = self.get_coords(row, col)
        size = self.cell_size * 0.7
        rect = self.canvas.create_rectangle(cx - size/2, cy - size/2, cx + size/2, cy + size/2, 
                                            fill=CONFIG["colors"]["agent"], outline=CONFIG["colors"]["border"], width=2)
        label = self.canvas.create_text(cx, cy, text=str(aid), fill="white", font=("Arial", max(6, int(self.cell_size/4)), "bold"))
        counter = self.canvas.create_text(cx, cy - size/1.5, text="", fill="black", font=("Arial", max(6, int(self.cell_size/4)), "bold"))
        self.agents[aid] = {"id": aid, "row": row, "col": col, "item": rect, "label": label, "counter": counter}
        self.update_occupancy()

    def add_obstacle(self, oid, row, col):
        if any(o["row"] == row and o["col"] == col for o in self.obstacles.values()):
            return
            
        cx, cy = self.get_coords(row, col)
        size = self.cell_size * 0.6
        oval = self.canvas.create_oval(cx - size/2, cy - size/2, cx + size/2, cy + size/2, 
                                       fill=CONFIG["colors"]["obstacle"], outline=CONFIG["colors"]["border"], width=2)
        self.obstacles[oid] = {"id": oid, "row": row, "col": col, "item": oval}
        self.update_occupancy()

    def add_task(self, tid, row, col, priority=None, has_priority=False):
        cx, cy = self.get_coords(row, col)
        size = self.cell_size * 0.6
        oval = self.canvas.create_oval(cx - size/2, cy - size/2, cx + size/2, cy + size/2, 
                                       fill=CONFIG["colors"]["task"], outline=CONFIG["colors"]["border"], width=2)
        items = [oval]
        if has_priority:
            text = self.canvas.create_text(cx, cy, text=str(priority), fill="black", font=("Arial", max(6, int(self.cell_size/4)), "bold"))
            items.append(text)
            
        self.tasks[tid] = {"id": tid, "row": row, "col": col, "item": oval, "items": items, "completed": False}

    def do_complete_task(self, cmd):
        tid = cmd.get("task_id")
        if tid in self.tasks:
            self.tasks[tid]["completed"] = True
            for item in self.tasks[tid]["items"]:
                self.canvas.itemconfig(item, fill=CONFIG["colors"]["completed_task"], state='hidden')

    def do_update_counter(self, cmd):
        aid = cmd.get("agent_id")
        count = cmd.get("count", 0)
        if aid in self.agents:
            text = str(count) if count > 0 else ""
            self.canvas.itemconfig(self.agents[aid]["counter"], text=text)

    def update_occupancy(self):
        self.occupancy.clear()
        for a in self.agents.values():
            self.occupancy.setdefault((a["row"], a["col"]), []).append(a["id"])
        for o in self.obstacles.values():
            self.occupancy.setdefault((o["row"], o["col"]), []).append(o["id"])

    def do_set_agent_position(self, cmd):
        aid = cmd.get("agent_id")
        nrow, ncol = cmd.get("row"), cmd.get("col")
        if aid not in self.agents: return
        
        agent = self.agents[aid]
        orow, ocol = agent["row"], agent["col"]
        agent["row"], agent["col"] = nrow, ncol
        
        self.update_occupancy()
        self.animate_move(agent["item"], orow, ocol, nrow, ncol, [agent["label"], agent["counter"]])

    def do_set_obstacle_positions(self, cmd):
        for pos in cmd.get("positions", []):
            oid = pos.get("id")
            nrow, ncol = pos.get("row"), pos.get("col")
            if oid in self.obstacles:
                if any(o["row"] == nrow and o["col"] == ncol for id_str, o in self.obstacles.items() if id_str != oid):
                    continue
                    
                obs = self.obstacles[oid]
                orow, ocol = obs["row"], obs["col"]
                obs["row"], obs["col"] = nrow, ncol
                self.animate_move(obs["item"], orow, ocol, nrow, ncol)
        self.update_occupancy()

    def animate_move(self, item, r1, c1, r2, c2, extra_items=None):
        if r1 == r2 and c1 == c2: return
        cx1, cy1 = self.get_coords(r1, c1)
        cx2, cy2 = self.get_coords(r2, c2)
        dx, dy = cx2 - cx1, cy2 - cy1
        
        steps = 10
        delay = int(CONFIG["animation_ms"] / steps)
        step_x = dx / steps
        step_y = dy / steps
        
        def anim_step(count):
            if count < steps:
                self.canvas.move(item, step_x, step_y)
                if extra_items:
                    for ex in extra_items:
                        self.canvas.move(ex, step_x, step_y)
                self.root.after(delay, lambda: anim_step(count + 1))
            else:
                final_cx, final_cy = self.get_coords(r2, c2)
                curr_cx, curr_cy = self.get_item_center(item)
                fix_dx, fix_dy = final_cx - curr_cx, final_cy - curr_cy
                self.canvas.move(item, fix_dx, fix_dy)
                if extra_items:
                    for ex in extra_items:
                        self.canvas.move(ex, fix_dx, fix_dy)
                        
        anim_step(0)

    def get_item_center(self, item):
        coords = self.canvas.coords(item)
        if len(coords) >= 4:
            return (coords[0] + coords[2])/2, (coords[1] + coords[3])/2
        return 0, 0

def main():
    root = tk.Tk()
    root.geometry("1000x700")
    gui = SimulationGUI(root)
    root.mainloop()

if __name__ == "__main__":
    main()
