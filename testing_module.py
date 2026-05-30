"""
testing_module.py
=================

Design and run scenarios that validate correctness, robustness, and performance of the system.
"""

import tkinter as tk
import random
import time
from gui_simulation import SimulationGUI
from algorithmic_module import AlgorithmicModule
from control_module import ControlManager

def generate_world():
    local_rand = random.Random()
    local_rand.seed(time.time())
    
    rows, cols = 30, 40
    
    valid_cells = set()
    num_rects = local_rand.randint(4, 7)
    
    # Generate a connected sequence of overlapping rectangles 
    # to form a varied, non-square map without internal walls.
    r_start, c_start = local_rand.randint(2, rows-8), 2
    for _ in range(num_rects):
        h, w = local_rand.randint(4, 9), local_rand.randint(6, 12)
        for r in range(r_start, r_start+h):
            for c in range(c_start, c_start+w):
                valid_cells.add((r, c))
        
        # Advance anchor for next rectangle to ensure overlap
        c_start += local_rand.randint(w//2 + 1, w-1)
        r_start += local_rand.randint(-h//2, h//2)
        
    cells = list(valid_cells)
    local_rand.shuffle(cells)
    
    num_agents = local_rand.randint(1, 4)
    num_tasks = local_rand.randint(2, 6)
    num_obstacles = local_rand.randint(10, 30)
    
    # Failsafe if map generated is unusually small
    if len(cells) < num_agents + num_tasks + num_obstacles:
        num_obstacles = max(0, len(cells) - num_agents - num_tasks)
        
    agents = [{"id": f"A{i+1}", "row": cells[i][0], "col": cells[i][1]} for i in range(num_agents)]
    obs_idx = num_agents
    
    obstacles = [{"id": f"O{i+1}", "row": cells[obs_idx+i][0], "col": cells[obs_idx+i][1], "mobile": local_rand.random() < 0.2} for i in range(num_obstacles)]
    task_idx = obs_idx + num_obstacles
    
    # 50/50 chance for tasks to have priority
    use_priority = local_rand.random() < 0.5
    
    # Generate a strict ordering if priority is enabled (1 is highest priority)
    priorities = list(range(1, num_tasks + 1))
    if use_priority:
        local_rand.shuffle(priorities)
    else:
        priorities = [1] * num_tasks
    
    tasks = []
    for i in range(num_tasks):
        r, c = cells[task_idx+i]
        tasks.append({
            "id": f"T{i+1}", 
            "row": r, "col": c, 
            "dwell_time": local_rand.randint(1, 5), 
            "priority": priorities[i],
            "has_priority": use_priority
        })
        
    return {
        "rows": rows, "cols": cols,
        "valid_cells": list(valid_cells),
        "agents": agents,
        "obstacles": obstacles,
        "tasks": tasks
    }

class DemoHarness:
    def __init__(self):
        self.root = tk.Tk()
        self.root.geometry("1000x700")
        self.gui = SimulationGUI(self.root)
        self.algo = AlgorithmicModule()
        self.control = ControlManager(self.gui, self.algo)
        self.level = 1
        
    def start(self):
        self.run_next_scenario()
        self.root.mainloop()
        
    def run_next_scenario(self):
        print(f"\n--- Starting Level {self.level} ---")
        world = generate_world()
        
        self.control.init_world(world)
        self.step_loop()
        
    def step_loop(self):
        is_done = self.control.step()
        if is_done:
            metrics = self.control.get_metrics()
            print(f"Level {self.level} Finished!")
            print(f"  - Total Ticks/Time: {metrics['total_time']}")
            print(f"  - Total Distance: {metrics['total_distance']}")
            print(f"  - Replans Executed: {metrics['replans']}")
            print(f"  - Collisions Prevented: {metrics['collisions_prevented']}")
            self.show_end_dialog()
        else:
            self.root.after(250, self.step_loop)

    def show_end_dialog(self):
        top = tk.Toplevel(self.root)
        top.title("Level Complete")
        
        # Center the dialog on the root window
        rw, rh = self.root.winfo_width(), self.root.winfo_height()
        rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
        top.geometry(f"300x150+{rx + rw//2 - 150}+{ry + rh//2 - 75}")
        
        top.transient(self.root)
        top.grab_set()
        
        lbl = tk.Label(top, text=f"Level {self.level} completed!\nWhat would you like to do?", font=("Arial", 12))
        lbl.pack(pady=20)
        
        btn_frame = tk.Frame(top)
        btn_frame.pack()
        
        def on_next():
            top.destroy()
            self.level += 1
            self.run_next_scenario()
            
        def on_exit():
            top.destroy()
            self.root.destroy()
            
        btn_next = tk.Button(btn_frame, text="NEXT", width=10, bg="#4CAF50", fg="white", font=("Arial", 10, "bold"), command=on_next)
        btn_next.pack(side=tk.LEFT, padx=15)
        
        btn_exit = tk.Button(btn_frame, text="EXIT", width=10, bg="#F44336", fg="white", font=("Arial", 10, "bold"), command=on_exit)
        btn_exit.pack(side=tk.LEFT, padx=15)

if __name__ == "__main__":
    demo = DemoHarness()
    demo.start()
