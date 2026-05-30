"""
control_module.py
=================

Acts as the runtime manager that coordinates the system and drives the GUI with authoritative state updates.
"""

import copy
import random

class ControlManager:
    def __init__(self, gui, algo, seed=42):
        self.gui = gui
        self.algo = algo
        self.seed = seed
        self.tick = 0
        
        self.agents = []
        self.tasks = []
        self.obstacles = []
        self.valid_cells = set()
        
        self.assignments = {}
        self.plans = {}
        
        self.metrics = {
            "total_distance": 0,
            "total_time": 0,
            "replans": 0,
            "collisions_prevented": 0
        }
        
    def init_world(self, config):
        self.tick = 0
        self.metrics = {
            "total_distance": 0,
            "total_time": 0,
            "replans": 0,
            "collisions_prevented": 0
        }
        
        self.agents = copy.deepcopy(config.get("agents", []))
        for a in self.agents:
            a["dwell_ticks"] = 0
            
        self.tasks = copy.deepcopy(config.get("tasks", []))
        for t in self.tasks:
            t["completed"] = False
            
        self.obstacles = copy.deepcopy(config.get("obstacles", []))
        self.valid_cells = config.get("valid_cells", [])
        
        self.assignments = self.algo.assign_tasks(self.agents, self.tasks)
        self.replan()
        
        if self.gui:
            self.gui.send_command({
                "type": "init_world",
                "rows": config.get("rows", 15),
                "cols": config.get("cols", 20),
                "valid_cells": self.valid_cells,
                "agents": self.agents,
                "obstacles": self.obstacles,
                "tasks": self.tasks
            })
            
    def replan(self):
        self.metrics["replans"] += 1
        uncompleted_tasks = [t for t in self.tasks if not t.get("completed", False)]
        self.plans, diagnostics = self.algo.plan_system(
            self.agents, uncompleted_tasks, self.assignments, self.obstacles, self.valid_cells, self.tick
        )
        return diagnostics
        
    def step(self):
        self.tick += 1
        replan_needed = False
        
        # 1. Environment Dynamics: Move mobile obstacles
        moving_obs = []
        static_obs = set()
        for obs in self.obstacles:
            if obs.get("mobile", False) and random.random() < 0.1:
                dr = random.choice([-1, 0, 1])
                dc = random.choice([-1, 0, 1]) if dr == 0 else 0
                nr, nc = obs["row"] + dr, obs["col"] + dc
                
                if (nr, nc) in self.valid_cells:
                    conflict = False
                    for a in self.agents:
                        if a["row"] == nr and a["col"] == nc: conflict = True
                    for t in self.tasks:
                        if not t.get("completed") and t["row"] == nr and t["col"] == nc: conflict = True
                    for o in self.obstacles:
                        if o["row"] == nr and o["col"] == nc: conflict = True
                        
                    if not conflict:
                        obs["row"], obs["col"] = nr, nc
                        moving_obs.append({"id": obs["id"], "row": nr, "col": nc})
                        replan_needed = True
            static_obs.add((obs["row"], obs["col"]))
                        
        if moving_obs and self.gui:
            self.gui.send_command({"type": "set_obstacle_positions", "positions": moving_obs})

        # 2. Agent intentions
        intended_moves = {}
        for agent in self.agents:
            aid = agent["id"]
            if aid in self.plans and len(self.plans[aid]) > 0:
                intended_moves[aid] = self.plans[aid][0]
            else:
                intended_moves[aid] = {"row": agent["row"], "col": agent["col"]}
                
        # 3. Validate moves against static obstacles and rules
        next_positions = {}
        for aid, move in intended_moves.items():
            r, c = move["row"], move["col"]
            
            if (r, c) in static_obs:
                self.metrics["collisions_prevented"] += 1
                next_positions[aid] = {"row": self.get_agent(aid)["row"], "col": self.get_agent(aid)["col"]}
                self.plans[aid] = [] # Invalidate path
                replan_needed = True
            else:
                next_positions[aid] = move
                
        # 4. Move agents and track Dwell Time
        for agent in self.agents:
            aid = agent["id"]
            prev_pos = (agent["row"], agent["col"])
            new_pos = (next_positions[aid]["row"], next_positions[aid]["col"])
            
            if prev_pos != new_pos:
                agent["row"], agent["col"] = new_pos[0], new_pos[1]
                self.metrics["total_distance"] += 1
                agent["dwell_ticks"] = 0 # reset dwell if moved
                if self.gui:
                    self.gui.send_command({"type": "set_agent_position", "agent_id": aid, "row": agent["row"], "col": agent["col"]})
            else:
                agent["dwell_ticks"] += 1
                    
            if aid in self.plans and len(self.plans[aid]) > 0:
                self.plans[aid].pop(0)
                
        # 5. Check task completion
        for task in self.tasks:
            if task.get("completed", False): 
                continue
            for agent in self.agents:
                if agent["row"] == task["row"] and agent["col"] == task["col"]:
                    if agent["dwell_ticks"] >= task.get("dwell_time", 1):
                        task["completed"] = True
                        replan_needed = True
                        if self.gui:
                            self.gui.send_command({"type": "complete_task", "task_id": task["id"]})
                    break
                    
        uncompleted_tasks = [t for t in self.tasks if not t.get("completed", False)]
        
        if not replan_needed:
            for agent in self.agents:
                aid = agent["id"]
                if len(self.plans.get(aid, [])) == 0:
                    tid = self.assignments.get(aid)
                    if tid:
                        task = next((t for t in uncompleted_tasks if t["id"] == tid), None)
                        if task and (agent["row"] != task["row"] or agent["col"] != task["col"]):
                            replan_needed = True
                            break

        if replan_needed and len(uncompleted_tasks) > 0:
            self.assignments = self.algo.assign_tasks(self.agents, uncompleted_tasks)
            self.replan()
            
        all_done = len(uncompleted_tasks) == 0
        if all_done:
            if self.metrics["total_time"] == 0:
                self.metrics["total_time"] = self.tick
            return True
            
        return False
        
    def get_agent(self, aid):
        for a in self.agents:
            if a["id"] == aid: return a
        return None

    def get_metrics(self):
        return self.metrics
