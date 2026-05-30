"""
algorithmic_module.py
=====================

Pure implementation of search and planning logic.
It provides task assignment and space-time A* path planning for multiagent coordination.

API:
----
- AlgorithmicModule(seed)
    - assign_tasks(agents, tasks): Returns a dict mapping agent_id -> task_id
    - plan_system(agents, tasks, assignments, obstacles, valid_cells, current_tick): 
        Returns (plans, diagnostics) where plans maps agent_id -> list of [row, col] coords.
"""

import math
import heapq
import random

def heuristic(a, b):
    # Chebyshev distance
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))

class DStarLite:
    def __init__(self, start, goal, valid_cells, static_obstacles):
        self.s_start = start
        self.s_goal = goal
        self.s_last = start
        self.valid_cells = set(valid_cells)
        self.static_obstacles = set(static_obstacles)
        self.dynamic_obstacles = set()
        
        self.U = {}
        self.km = 0
        self.rhs = {}
        self.g = {}
        
        self.rhs[self.s_goal] = 0
        self.U[self.s_goal] = self.calculate_key(self.s_goal)
        self.compute_shortest_path()
        
    def calculate_key(self, s):
        k2 = min(self.g.get(s, float('inf')), self.rhs.get(s, float('inf')))
        k1 = k2 + heuristic(self.s_start, s) + self.km
        return (k1, k2)
        
    def top_key(self):
        if not self.U:
            return (float('inf'), float('inf'))
        return min(self.U.values())
        
    def pop(self):
        s = min(self.U.keys(), key=lambda k: self.U[k])
        self.U.pop(s)
        return s
        
    def update_vertex(self, u):
        if u != self.s_goal:
            min_rhs = float('inf')
            for dr, dc in [(-1,0), (1,0), (0,-1), (0,1), (-1,-1), (-1,1), (1,-1), (1,1)]:
                n = (u[0]+dr, u[1]+dc)
                if n in self.valid_cells and n not in self.static_obstacles and n not in self.dynamic_obstacles:
                    c = 1.0 if (dr == 0 or dc == 0) else 1.414
                    min_rhs = min(min_rhs, self.g.get(n, float('inf')) + c)
            self.rhs[u] = min_rhs
            
        if u in self.U:
            self.U.pop(u)
            
        if self.g.get(u, float('inf')) != self.rhs.get(u, float('inf')):
            self.U[u] = self.calculate_key(u)
            
    def compute_shortest_path(self):
        # We need a complete heuristic map for the space-time search.
        # Expand until U is empty to ensure all reachable g-values are computed.
        while self.U:
            k_old = self.top_key()
            u = self.pop()
            
            k_new = self.calculate_key(u)
            if k_old < k_new:
                self.U[u] = k_new
            elif self.g.get(u, float('inf')) > self.rhs.get(u, float('inf')):
                self.g[u] = self.rhs.get(u, float('inf'))
                for dr, dc in [(-1,0), (1,0), (0,-1), (0,1), (-1,-1), (-1,1), (1,-1), (1,1)]:
                    n = (u[0]+dr, u[1]+dc)
                    self.update_vertex(n)
            else:
                self.g[u] = float('inf')
                self.update_vertex(u)
                for dr, dc in [(-1,0), (1,0), (0,-1), (0,1), (-1,-1), (-1,1), (1,-1), (1,1)]:
                    n = (u[0]+dr, u[1]+dc)
                    self.update_vertex(n)
                    
    def update_obstacles(self, new_dynamic_obstacles, current_start):
        changed = False
        new_obs_set = set(new_dynamic_obstacles)
        diff = self.dynamic_obstacles.symmetric_difference(new_obs_set)
        
        if diff:
            self.dynamic_obstacles = new_obs_set
            self.km += heuristic(self.s_last, current_start)
            self.s_last = current_start
            for obs in diff:
                self.update_vertex(obs)
                for dr, dc in [(-1,0), (1,0), (0,-1), (0,1), (-1,-1), (-1,1), (1,-1), (1,1)]:
                    n = (obs[0]+dr, obs[1]+dc)
                    self.update_vertex(n)
            self.compute_shortest_path()

class AlgorithmicModule:
    def __init__(self, seed=42):
        self.seed = seed
        random.seed(self.seed)
        self.dstar_instances = {}
        self.last_assignments = {}

    def assign_tasks(self, agents, tasks):
        """
        Global greedy task assignment based on lowest cost across all agents and tasks.
        """
        assignments = {}
        unassigned_tasks = set(t["id"] for t in tasks)
        unassigned_agents = set(a["id"] for a in agents)
        
        tasks_dict = {t["id"]: t for t in tasks}
        agent_dict = {a["id"]: a for a in agents}
        
        min_uncompleted_priority = min([t.get("priority", 1) for t in tasks]) if tasks else 1
        
        # Calculate costs for all (agent, task) pairs
        pair_costs = []
        for aid in unassigned_agents:
            agent = agent_dict[aid]
            for tid in unassigned_tasks:
                task = tasks_dict[tid]
                priority = task.get("priority", 1)
                dwell_time = task.get("dwell_time", 1)
                dist = heuristic((agent["row"], agent["col"]), (task["row"], task["col"]))
                
                # Base cost
                cost = dist + dwell_time
                
                # Soft Constraint: One-time Priority Penalty (+10)
                if priority > min_uncompleted_priority:
                    cost += 10
                    
                pair_costs.append((cost, aid, tid))
                
        # Sort by cost ascending, then aid, then tid for deterministic tie-breaking
        pair_costs.sort(key=lambda x: (x[0], x[1], x[2]))
        
        for cost, aid, tid in pair_costs:
            if aid in unassigned_agents and tid in unassigned_tasks:
                assignments[aid] = tid
                unassigned_agents.remove(aid)
                unassigned_tasks.remove(tid)
                
            if not unassigned_agents or not unassigned_tasks:
                break
                
        return assignments

    def plan_system(self, agents, tasks, assignments, static_obs_list, valid_cells, current_time=0):
        """
        Plans paths for all agents using Two-Layer Routing:
        - Optimal Layer: D* Lite for 2D dynamic paths.
        - Fast Response Layer: Space-Time Weighted A* for collision avoidance.
        """
        static_obstacles = set((o["row"], o["col"]) for o in static_obs_list if not o.get("mobile", False))
        mobile_obstacles = set((o["row"], o["col"]) for o in static_obs_list if o.get("mobile", False))
        valid_cells_set = set(tuple(c) for c in valid_cells)
        
        space_time_obstacles = set()
        goal_reservations = {} # cell -> time from which it is occupied
        
        plans = {}
        diagnostics = {}
        tasks_dict = {t["id"]: t for t in tasks}
        
        # Priority order: ID based.
        priority_order = sorted(agents, key=lambda a: a["id"])
        
        min_uncompleted_priority = min([t.get("priority", 1) for t in tasks]) if tasks else 1
        
        for agent in priority_order:
            aid = agent["id"]
            start = (agent["row"], agent["col"])
            
            if aid not in assignments:
                plans[aid] = [{"row": start[0], "col": start[1]}]
                diagnostics[aid] = {"status": "No task assigned", "cost": 0, "estimated_completion": None}
                for t in range(current_time, current_time + 50):
                    space_time_obstacles.add((start[0], start[1], t))
                goal_reservations[start] = current_time
                continue
                
            tid = assignments[aid]
            task = tasks_dict[tid]
            goal = (task["row"], task["col"])
            
            # Manage D* Lite instance (Optimal Layer)
            if aid not in self.dstar_instances or self.last_assignments.get(aid) != tid:
                self.dstar_instances[aid] = DStarLite(start, goal, valid_cells_set, static_obstacles)
            
            dstar = self.dstar_instances[aid]
            dstar.s_start = start
            dstar.update_obstacles(mobile_obstacles, start)
            
            # Fast Response Layer: Space-Time search
            all_obstacles = static_obstacles.union(mobile_obstacles)
            path, cost = self._fast_response_space_time_search(
                start, goal, valid_cells_set, all_obstacles, space_time_obstacles, 
                goal_reservations, current_time, dstar
            )
            
            if path:
                # Add priority penalty to reported cost for diagnostics
                if task.get("priority", 1) > min_uncompleted_priority:
                    cost += 10
                    
                plans[aid] = [{"row": r, "col": c} for r, c in path]
                if len(plans[aid]) > 1:
                    plans[aid] = plans[aid][1:]
                    
                diagnostics[aid] = {
                    "status": "Success", 
                    "cost": cost, 
                    "estimated_completion": current_time + len(path)
                }
                for t, (r, c) in enumerate(path):
                    space_time_obstacles.add((r, c, current_time + t))
                    
                arrival_time = current_time + len(path) - 1
                dwell_time = task.get("dwell_time", 1)
                for t in range(1, dwell_time + 1):
                    space_time_obstacles.add((goal[0], goal[1], arrival_time + t))
            else:
                plans[aid] = [{"row": start[0], "col": start[1]}]
                diagnostics[aid] = {"status": "Failed to find path", "cost": float('inf'), "estimated_completion": None}
                for t in range(current_time, current_time + 5):
                    space_time_obstacles.add((start[0], start[1], t))
                
        self.last_assignments = assignments.copy()
        return plans, diagnostics

    def _fast_response_space_time_search(self, start_pos, goal_pos, valid_cells, static_obstacles, space_time_obstacles, goal_reservations, start_time, dstar_instance, max_time_horizon=200):
        h_start = dstar_instance.g.get(start_pos, float('inf'))
        if h_start == float('inf'):
            return None, float('inf') # Goal is mathematically unreachable in 2D
            
        open_set = []
        weight = 1.5 # Fast heuristic response
        
        heapq.heappush(open_set, (weight * h_start, 0, (start_pos[0], start_pos[1], start_time)))
        
        came_from = {}
        g_score = {(start_pos[0], start_pos[1], start_time): 0}
        
        while open_set:
            _, current_g, current_state = heapq.heappop(open_set)
            r, c, t = current_state
            
            if (r, c) == goal_pos:
                path = []
                curr = current_state
                while curr in came_from:
                    path.append((curr[0], curr[1]))
                    curr = came_from[curr]
                path.append((start_pos[0], start_pos[1]))
                path.reverse()
                return path, current_g
                
            if t - start_time > max_time_horizon:
                continue
                
            neighbors = []
            neighbors.append((r, c, t + 1, 1.0)) # Wait
            
            for dr in [-1, 0, 1]:
                for dc in [-1, 0, 1]:
                    if dr == 0 and dc == 0: continue
                    nr, nc = r + dr, c + dc
                    if (nr, nc) in valid_cells and (nr, nc) not in static_obstacles:
                        move_cost = 1.0 if (dr == 0 or dc == 0) else 1.414
                        neighbors.append((nr, nc, t + 1, move_cost))
                        
            for nr, nc, nt, cost in neighbors:
                if (nr, nc, nt) in space_time_obstacles: continue
                if (nr, nc, t) in space_time_obstacles and (r, c, nt) in space_time_obstacles: continue
                
                if (nr, nc) in goal_reservations and nt >= goal_reservations[(nr, nc)]:
                    continue
                    
                tentative_g = current_g + cost
                neighbor_state = (nr, nc, nt)
                
                if neighbor_state not in g_score or tentative_g < g_score[neighbor_state]:
                    came_from[neighbor_state] = current_state
                    g_score[neighbor_state] = tentative_g
                    
                    base_h = dstar_instance.g.get((nr, nc), float('inf'))
                    if base_h == float('inf'):
                        continue # Node is mathematically unreachable in 2D, avoid completely.
                        
                    f_score = tentative_g + weight * base_h
                    heapq.heappush(open_set, (f_score, tentative_g, neighbor_state))
                    
        return None, float('inf')
