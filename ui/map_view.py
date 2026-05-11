"""Pygame unified city map.

Exposes 5 toggleable layers exactly as the spec lists:
 1. Transportation routes
 2. Utility networks (power=red, water=blue, fiber=green)
 3. Emergency vehicle positions
 4. Garbage truck routes
 5. District resource allocations (heatmap)

Layer opacity is controlled by per-layer slider widgets along the right side.
Clicking a subsystem name in the layer panel emits a `drilldown_request` so the
dashboard can show that subsystem's algorithm visualization.
"""
from __future__ import annotations
import pygame
import math
from typing import Callable, Dict, List, Tuple

from city.world import World


# Layer identifiers
LAYERS = [
    ("transport", "Transportation"),
    ("utilities", "Utility Networks"),
    ("emergency", "Emergency Vehicles"),
    ("waste", "Garbage Routes"),
    ("resources", "Resource Allocation"),
]

LAYER_COLORS = {
    "transport": (255, 200, 60),
    "utilities": (220, 220, 220),
    "emergency": (255, 80, 80),
    "waste": (90, 200, 120),
    "resources": (180, 150, 255),
}

LAYER_ICON_HINTS = {
    "transport": "Buses, cars, closed roads",
    "utilities": "Power / Water / Fiber",
    "emergency": "Ambulances & incidents",
    "waste": "Garbage truck routes",
    "resources": "Budget allocation per district",
}

# Window layout
WIDTH = 1280
HEIGHT = 760
PANEL_W = 280
MAP_W = WIDTH - PANEL_W
MARGIN = 20  # margin around map drawable area

# Palette (cohesive dark UI)
COL_BG = (18, 22, 32)
COL_GRID = (28, 34, 46)
COL_LAND = (32, 40, 56)
COL_LAND_EDGE = (60, 72, 96)
COL_DISTRICT = (44, 54, 74)
COL_DISTRICT_EDGE = (90, 110, 140)
COL_DISTRICT_HI = (60, 76, 104)
COL_TEXT = (225, 230, 245)
COL_TEXT_DIM = (150, 160, 180)
COL_PANEL = (26, 32, 46)
COL_PANEL_ROW = (38, 46, 64)
COL_ROAD = (90, 100, 120)
COL_ROAD_ARTERIAL = (130, 140, 165)


class MapView:
    def __init__(self, world: World, on_drilldown: Callable[[str], None]) -> None:
        pygame.init()
        pygame.display.set_caption("Smart City Simulator — Map")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("Arial", 14)
        self.font_small = pygame.font.SysFont("Arial", 11)
        self.font_tiny = pygame.font.SysFont("Arial", 10)
        self.font_title = pygame.font.SysFont("Arial", 16, bold=True)
        self.font_district = pygame.font.SysFont("Arial", 13, bold=True)
        self.world = world
        self.on_drilldown = on_drilldown

        # Each layer has visible flag + opacity 0..255
        self.layer_visible: Dict[str, bool] = {k: True for k, _ in LAYERS}
        self.layer_opacity: Dict[str, int] = {k: 220 for k, _ in LAYERS}

        # Cached layer rectangles for click hit-testing
        self._row_rects: Dict[str, pygame.Rect] = {}
        self._slider_rects: Dict[str, pygame.Rect] = {}
        self._dragging_slider: str | None = None

        # Pre-build a subtle background grid (cached as surface)
        self._bg = self._build_background()

    # ------------- coordinate transform -------------
    def world_to_screen(self, pos: Tuple[float, float]) -> Tuple[int, int]:
        # World canvas is 1000x700. Map area = (MAP_W - 2*MARGIN) x (HEIGHT - 2*MARGIN).
        sx = int(MARGIN + pos[0] * ((MAP_W - 2 * MARGIN) / 1000.0))
        sy = int(MARGIN + pos[1] * ((HEIGHT - 2 * MARGIN) / 700.0))
        return sx, sy

    # ------------- background -----------------------
    def _build_background(self) -> pygame.Surface:
        surf = pygame.Surface((MAP_W, HEIGHT))
        surf.fill(COL_BG)
        # land area (rounded panel)
        land_rect = pygame.Rect(MARGIN - 6, MARGIN - 6,
                                MAP_W - 2 * (MARGIN - 6), HEIGHT - 2 * (MARGIN - 6))
        pygame.draw.rect(surf, COL_LAND, land_rect, border_radius=12)
        pygame.draw.rect(surf, COL_LAND_EDGE, land_rect, 1, border_radius=12)
        # subtle grid lines (every 50 world units)
        step = 50
        for wx in range(0, 1001, step):
            sx, _ = self.world_to_screen((wx, 0))
            pygame.draw.line(surf, COL_GRID, (sx, MARGIN), (sx, HEIGHT - MARGIN), 1)
        for wy in range(0, 701, step):
            _, sy = self.world_to_screen((0, wy))
            pygame.draw.line(surf, COL_GRID, (MARGIN, sy), (MAP_W - MARGIN, sy), 1)
        # title in top-left corner
        title_font = pygame.font.SysFont("Arial", 14, bold=True)
        title = title_font.render("CITY MAP", True, COL_TEXT_DIM)
        surf.blit(title, (MARGIN + 4, MARGIN + 4))
        return surf

    # ------------- public ----------------------------
    def render(
        self,
        transport,
        utilities,
        emergency,
        waste,
        resources,
        kpis,
        utility_overlays,  # dict with 'power', 'water', 'fiber' lists of edge indices into utility_graph
    ) -> bool:
        """Returns False if user closed the window."""
        for evt in pygame.event.get():
            if evt.type == pygame.QUIT:
                return False
            elif evt.type == pygame.MOUSEBUTTONDOWN and evt.button == 1:
                self._handle_click(evt.pos)
            elif evt.type == pygame.MOUSEBUTTONUP and evt.button == 1:
                self._dragging_slider = None
            elif evt.type == pygame.MOUSEMOTION:
                if self._dragging_slider:
                    self._update_slider(self._dragging_slider, evt.pos)

        self.screen.blit(self._bg, (0, 0))
        # Resource heatmap goes UNDER districts so circles read clearly
        if self.layer_visible["resources"]:
            self._draw_resources_layer(resources)
        self._draw_districts()
        if self.layer_visible["transport"]:
            self._draw_transport_layer(transport)
        if self.layer_visible["utilities"]:
            self._draw_utility_layer(utility_overlays)
        if self.layer_visible["waste"]:
            self._draw_waste_layer(waste)
        if self.layer_visible["emergency"]:
            self._draw_emergency_layer(emergency)
        # District labels render LAST so they always sit on top
        self._draw_district_labels()
        self._draw_legend()
        self._draw_panel(kpis)

        pygame.display.flip()
        self.clock.tick(30)
        return True

    # ------------- drawing helpers -------------------
    def _alpha(self, layer: str, rgb: Tuple[int, int, int]) -> Tuple[int, int, int, int]:
        return (*rgb, self.layer_opacity[layer])

    def _blit_alpha_line(self, layer: str, color: Tuple[int, int, int], a, b, width: int = 2) -> None:
        # Clip to map area
        x1, y1 = a
        x2, y2 = b
        s = pygame.Surface((MAP_W, HEIGHT), pygame.SRCALPHA)
        pygame.draw.line(s, self._alpha(layer, color), (x1, y1), (x2, y2), width)
        self.screen.blit(s, (0, 0))

    def _blit_alpha_circle(self, layer: str, color, pos, radius: int) -> None:
        s = pygame.Surface((radius * 2 + 4, radius * 2 + 4), pygame.SRCALPHA)
        pygame.draw.circle(s, self._alpha(layer, color), (radius + 2, radius + 2), radius)
        self.screen.blit(s, (pos[0] - radius - 2, pos[1] - radius - 2))

    def _draw_districts(self) -> None:
        """Draw district plates as the visual base for the city."""
        for d in self.world.districts:
            cx, cy = self.world_to_screen(d.center)
            r = 80
            # soft outer glow
            glow = pygame.Surface((r * 2 + 30, r * 2 + 30), pygame.SRCALPHA)
            pygame.draw.circle(glow, (90, 110, 140, 25), (r + 15, r + 15), r + 14)
            self.screen.blit(glow, (cx - r - 15, cy - r - 15))
            # main disc (slightly tinted by importance)
            tint = int(d.importance * 14)
            base = (COL_DISTRICT[0] + tint, COL_DISTRICT[1] + tint, COL_DISTRICT[2] + tint)
            pygame.draw.circle(self.screen, base, (cx, cy), r)
            pygame.draw.circle(self.screen, COL_DISTRICT_EDGE, (cx, cy), r, 2)

    def _draw_district_labels(self) -> None:
        """District name + population, drawn on a translucent pill above the disc."""
        for d in self.world.districts:
            cx, cy = self.world_to_screen(d.center)
            name = self.font_district.render(d.name, True, COL_TEXT)
            pop_text = f"pop {d.population // 1000}k"
            pop = self.font_tiny.render(pop_text, True, COL_TEXT_DIM)
            pad_x, pad_y = 10, 4
            box_w = max(name.get_width(), pop.get_width()) + pad_x * 2
            box_h = name.get_height() + pop.get_height() + pad_y * 2 + 1
            # label sits just above the circle
            box_x = cx - box_w // 2
            box_y = cy - 80 - box_h - 4
            pill = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
            pygame.draw.rect(pill, (16, 22, 34, 220), pill.get_rect(), border_radius=6)
            pygame.draw.rect(pill, (90, 110, 140, 180), pill.get_rect(), 1, border_radius=6)
            self.screen.blit(pill, (box_x, box_y))
            self.screen.blit(name, (box_x + (box_w - name.get_width()) // 2, box_y + pad_y))
            self.screen.blit(
                pop,
                (box_x + (box_w - pop.get_width()) // 2,
                 box_y + pad_y + name.get_height()),
            )

    # ---------------- layers -----------------------
    def _draw_utility_layer(self, overlays: Dict[str, List[int]]) -> None:
        g = self.world.utility_graph
        color_map = {"power": (235, 90, 90), "water": (80, 150, 240), "fiber": (110, 220, 140)}
        offsets = {"power": (-2, -2), "water": (0, 0), "fiber": (2, 2)}
        for kind, edge_ids in overlays.items():
            color = color_map[kind]
            ox, oy = offsets[kind]
            for idx in edge_ids:
                e = g.edges[idx]
                if e.closed:
                    continue
                u = self.world_to_screen(g.nodes[e.u])
                v = self.world_to_screen(g.nodes[e.v])
                self._blit_alpha_line(
                    "utilities", color, (u[0] + ox, u[1] + oy), (v[0] + ox, v[1] + oy), 2
                )
        # production nodes (drawn solid + outlined diamond shape)
        for n in self.world.substations:
            self._draw_diamond(self.world_to_screen(g.nodes[n]), 6, color_map["power"])
        for n in self.world.water_plants:
            self._draw_diamond(self.world_to_screen(g.nodes[n]), 6, color_map["water"])
        for n in self.world.fiber_hubs:
            self._draw_diamond(self.world_to_screen(g.nodes[n]), 6, color_map["fiber"])

    def _draw_diamond(self, pos, size, color):
        x, y = pos
        s = pygame.Surface((size * 2 + 6, size * 2 + 6), pygame.SRCALPHA)
        pts = [(size + 3, 1), (size * 2 + 5, size + 3), (size + 3, size * 2 + 5), (1, size + 3)]
        pygame.draw.polygon(s, (*color, self.layer_opacity["utilities"]), pts)
        pygame.draw.polygon(s, (255, 255, 255, 120), pts, 1)
        self.screen.blit(s, (x - size - 3, y - size - 3))

    def _draw_transport_layer(self, transport) -> None:
        # Draw arterials thicker and intra-district roads thinner.
        # Heuristic: an edge is "arterial" if its two endpoints belong to *different* district name prefixes.
        roads = self.world.road_graph
        closed_midpoints = []
        for e in roads.edges:
            u_id = e.u
            v_id = e.v
            arterial = self._is_arterial(u_id, v_id)
            up = self.world_to_screen(roads.nodes[e.u])
            vp = self.world_to_screen(roads.nodes[e.v])
            if e.closed:
                self._blit_alpha_line("transport", (70, 70, 85), up, vp, 2)
                mid = ((up[0] + vp[0]) // 2, (up[1] + vp[1]) // 2)
                closed_midpoints.append(mid)
            else:
                width = 3 if arterial else 2
                color = COL_ROAD_ARTERIAL if arterial else COL_ROAD
                self._blit_alpha_line("transport", color, up, vp, width)
        # intersection nodes
        for node_id, pos in roads.nodes.items():
            self._blit_alpha_circle("transport", (130, 140, 160), self.world_to_screen(pos), 2)
        # closed-road ❌ marker
        for mid in closed_midpoints:
            s = pygame.Surface((18, 18), pygame.SRCALPHA)
            color = (255, 90, 50, self.layer_opacity["transport"])
            pygame.draw.circle(s, (40, 22, 22, 200), (9, 9), 8)
            pygame.draw.line(s, color, (4, 4), (13, 13), 3)
            pygame.draw.line(s, color, (13, 4), (4, 13), 3)
            self.screen.blit(s, (mid[0] - 9, mid[1] - 9))
        # vehicles
        for veh in transport.vehicles:
            if veh.pos_idx >= len(veh.path) - 1:
                continue
            a = roads.nodes[veh.path[veh.pos_idx]]
            b = roads.nodes[veh.path[veh.pos_idx + 1]]
            x = a[0] + (b[0] - a[0]) * veh.progress
            y = a[1] + (b[1] - a[1]) * veh.progress
            sx, sy = self.world_to_screen((x, y))
            if veh.kind == "bus":
                # rounded rectangle "bus"
                s = pygame.Surface((14, 8), pygame.SRCALPHA)
                pygame.draw.rect(s, (255, 200, 60, self.layer_opacity["transport"]),
                                 s.get_rect(), border_radius=2)
                pygame.draw.rect(s, (40, 30, 10, 180), s.get_rect(), 1, border_radius=2)
                self.screen.blit(s, (sx - 7, sy - 4))
            else:
                self._blit_alpha_circle("transport", (210, 210, 210), (sx, sy), 3)

    def _is_arterial(self, u: str, v: str) -> bool:
        # Node IDs look like "Downtown_I2"; arterial means different district prefix.
        ud = u.split("_")[0] if "_" in u else u
        vd = v.split("_")[0] if "_" in v else v
        return ud != vd

    def _draw_waste_layer(self, waste) -> None:
        for t in waste.trucks:
            if len(t.path) < 2 or t.pos_idx >= len(t.path) - 1:
                continue
            for i in range(len(t.path) - 1):
                a = self.world_to_screen(self.world.road_graph.nodes[t.path[i]])
                b = self.world_to_screen(self.world.road_graph.nodes[t.path[i + 1]])
                self._blit_alpha_line("waste", (60, 130, 80), a, b, 1)
            a = self.world.road_graph.nodes[t.path[t.pos_idx]]
            b = self.world.road_graph.nodes[t.path[t.pos_idx + 1]]
            x = a[0] + (b[0] - a[0]) * t.progress
            y = a[1] + (b[1] - a[1]) * t.progress
            sx, sy = self.world_to_screen((x, y))
            # truck = small rectangle
            s = pygame.Surface((12, 8), pygame.SRCALPHA)
            pygame.draw.rect(s, (90, 200, 120, self.layer_opacity["waste"]),
                             s.get_rect(), border_radius=2)
            pygame.draw.rect(s, (20, 50, 30, 200), s.get_rect(), 1, border_radius=2)
            self.screen.blit(s, (sx - 6, sy - 4))

    def _draw_emergency_layer(self, emergency) -> None:
        # incidents — pulse + ring
        for inc in emergency.incidents:
            if inc.handled:
                continue
            pos = self.world_to_screen(self.world.road_graph.nodes[inc.location])
            pulse = 7 + int(2 * math.sin(pygame.time.get_ticks() / 150.0))
            ring = pygame.Surface((pulse * 2 + 8, pulse * 2 + 8), pygame.SRCALPHA)
            pygame.draw.circle(ring, (255, 80, 80, self.layer_opacity["emergency"]),
                               (pulse + 4, pulse + 4), pulse, 2)
            pygame.draw.circle(ring, (255, 80, 80, self.layer_opacity["emergency"] // 2),
                               (pulse + 4, pulse + 4), max(2, pulse - 3))
            self.screen.blit(ring, (pos[0] - pulse - 4, pos[1] - pulse - 4))
        # active dispatch routes
        for u in emergency.units:
            if u.status == "en_route" and len(u.path) >= 2:
                for i in range(u.pos_idx, len(u.path) - 1):
                    a = self.world_to_screen(self.world.road_graph.nodes[u.path[i]])
                    b = self.world_to_screen(self.world.road_graph.nodes[u.path[i + 1]])
                    self._blit_alpha_line("emergency", (220, 100, 100), a, b, 1)
        # units: cross icon for ambulances, square for fire
        for u in emergency.units:
            if u.path and u.pos_idx < len(u.path) - 1:
                a = self.world.road_graph.nodes[u.path[u.pos_idx]]
                b = self.world.road_graph.nodes[u.path[u.pos_idx + 1]]
                x = a[0] + (b[0] - a[0]) * u.progress
                y = a[1] + (b[1] - a[1]) * u.progress
                pos = self.world_to_screen((x, y))
            else:
                pos = self.world_to_screen(self.world.road_graph.nodes[u.location])
            if u.unit_id.startswith("AMB"):
                self._draw_emergency_icon(pos, "+", (255, 240, 80))
            else:
                self._draw_emergency_icon(pos, "F", (255, 120, 60))

    def _draw_emergency_icon(self, pos, glyph, color):
        x, y = pos
        s = pygame.Surface((16, 16), pygame.SRCALPHA)
        pygame.draw.circle(s, (*color, self.layer_opacity["emergency"]), (8, 8), 7)
        pygame.draw.circle(s, (40, 20, 20, 220), (8, 8), 7, 1)
        glyph_surf = self.font_small.render(glyph, True, (30, 30, 30))
        s.blit(glyph_surf,
               (8 - glyph_surf.get_width() // 2, 8 - glyph_surf.get_height() // 2))
        self.screen.blit(s, (x - 8, y - 8))

    def _draw_resources_layer(self, resources) -> None:
        """District-level budget heatmap drawn as a soft halo behind each district."""
        if not resources.plan:
            return
        year_spend = resources.plan[0]
        total = sum(year_spend.values()) or 1
        for d in self.world.districts:
            cx, cy = self.world_to_screen(d.center)
            level = (sum(year_spend.values()) / total) * d.importance
            radius = int(95 + level * 35)
            s = pygame.Surface((radius * 2 + 6, radius * 2 + 6), pygame.SRCALPHA)
            # multiple soft rings for a real heatmap feel
            for i, alpha in enumerate([28, 20, 12]):
                pygame.draw.circle(
                    s, (180, 150, 255, max(8, self.layer_opacity["resources"] * alpha // 255)),
                    (radius + 3, radius + 3), max(0, radius - i * 14)
                )
            self.screen.blit(s, (cx - radius - 3, cy - radius - 3))

    def _draw_legend(self) -> None:
        """Compact legend in the bottom-left so the user can read symbols at a glance."""
        items = [
            ("Bus",             (255, 200, 60), "rect"),
            ("Car",             (210, 210, 210),"circle"),
            ("Closed road",     (255, 90, 50),  "x"),
            ("Power line",      (235, 90, 90),  "line"),
            ("Water main",      (80, 150, 240), "line"),
            ("Fiber line",      (110, 220, 140),"line"),
            ("Utility Hub",     (220, 220, 220),"diamond"),
            ("Ambulance",       (255, 240, 80), "amb_icon"),
            ("Fire Truck",      (255, 120, 60), "fire_icon"),
            ("Incident",        (255, 80, 80),  "ring"),
            ("Garbage truck",   (90, 200, 120), "rect"),
        ]
        line_h = 16
        pad_x, pad_y = 10, 8
        title_h = 16
        box_w = 168
        box_h = title_h + pad_y * 2 + line_h * len(items)
        bx = MARGIN + 4
        by = HEIGHT - MARGIN - box_h - 4
        bg = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
        pygame.draw.rect(bg, (16, 22, 34, 220), bg.get_rect(), border_radius=8)
        pygame.draw.rect(bg, (90, 110, 140, 180), bg.get_rect(), 1, border_radius=8)
        self.screen.blit(bg, (bx, by))
        title = self.font_small.render("LEGEND", True, COL_TEXT_DIM)
        self.screen.blit(title, (bx + pad_x, by + 4))
        y = by + 4 + title_h
        for label, color, kind in items:
            cx_icon = bx + pad_x + 8
            cy_icon = y + line_h // 2
            if kind == "line":
                pygame.draw.line(self.screen, color, (cx_icon - 6, cy_icon),
                                 (cx_icon + 6, cy_icon), 2)
            elif kind == "rect":
                pygame.draw.rect(self.screen, color,
                                 pygame.Rect(cx_icon - 6, cy_icon - 3, 12, 6), border_radius=1)
            elif kind == "circle":
                pygame.draw.circle(self.screen, color, (cx_icon, cy_icon), 4)
            elif kind == "ring":
                pygame.draw.circle(self.screen, color, (cx_icon, cy_icon), 5, 1)
            elif kind == "x":
                pygame.draw.line(self.screen, color, (cx_icon - 4, cy_icon - 4),
                                 (cx_icon + 4, cy_icon + 4), 2)
                pygame.draw.line(self.screen, color, (cx_icon + 4, cy_icon - 4),
                                 (cx_icon - 4, cy_icon + 4), 2)
            elif kind == "diamond":
                self._draw_diamond((cx_icon, cy_icon), 5, color)
            elif kind == "amb_icon":
                self._draw_emergency_icon((cx_icon, cy_icon), "+", color)
            elif kind == "fire_icon":
                self._draw_emergency_icon((cx_icon, cy_icon), "F", color)
            self.screen.blit(self.font_small.render(label, True, COL_TEXT),
                             (cx_icon + 14, y + 1))
            y += line_h

    # ------------- side panel -----------------------
    def _draw_panel(self, kpis) -> None:
        x0 = MAP_W
        pygame.draw.rect(self.screen, COL_PANEL, (x0, 0, PANEL_W, HEIGHT))
        pygame.draw.line(self.screen, (60, 70, 90), (x0, 0), (x0, HEIGHT), 2)

        y = 14
        title = self.font_title.render("Layer Control", True, COL_TEXT)
        self.screen.blit(title, (x0 + 14, y))
        sub = self.font_small.render("toggle visibility · drag opacity", True, COL_TEXT_DIM)
        self.screen.blit(sub, (x0 + 14, y + 18))
        y += 42

        for key, label in LAYERS:
            row = pygame.Rect(x0 + 12, y, PANEL_W - 24, 64)
            self._row_rects[key] = row
            color = LAYER_COLORS[key]
            # row card
            pygame.draw.rect(self.screen, COL_PANEL_ROW, row, border_radius=6)
            # left color stripe
            stripe = pygame.Rect(row.x, row.y, 4, row.height)
            pygame.draw.rect(self.screen, color, stripe, border_radius=2)
            # checkbox
            cb = pygame.Rect(row.x + 12, row.y + 9, 16, 16)
            pygame.draw.rect(self.screen, (80, 90, 110), cb, 1, border_radius=2)
            if self.layer_visible[key]:
                pygame.draw.rect(self.screen, color, cb.inflate(-4, -4), border_radius=1)
            txt = self.font.render(label, True, COL_TEXT)
            self.screen.blit(txt, (cb.right + 8, row.y + 6))
            # hint text
            hint = self.font_small.render(LAYER_ICON_HINTS[key], True, COL_TEXT_DIM)
            self.screen.blit(hint, (cb.right + 8, row.y + 24))
            # opacity slider
            sl = pygame.Rect(row.x + 12, row.y + 46, row.width - 70, 5)
            self._slider_rects[key] = sl
            pygame.draw.rect(self.screen, (60, 70, 90), sl, border_radius=3)
            knob_x = sl.x + int((self.layer_opacity[key] / 255) * sl.width)
            pygame.draw.circle(self.screen, color, (knob_x, sl.y + 2), 6)
            pct = self.font_small.render(f"{int(self.layer_opacity[key]/255*100)}%",
                                         True, COL_TEXT_DIM)
            self.screen.blit(pct, (sl.right + 10, sl.y - 5))
            y += 72

        # KPI mini-summary card
        y += 6
        card = pygame.Rect(x0 + 12, y, PANEL_W - 24, 160)
        pygame.draw.rect(self.screen, COL_PANEL_ROW, card, border_radius=6)
        self.screen.blit(self.font_title.render("City Health", True, COL_TEXT),
                         (card.x + 12, card.y + 8))
        score = kpis.city_health_score
        bar = pygame.Rect(card.x + 12, card.y + 32, card.width - 24, 14)
        pygame.draw.rect(self.screen, (44, 52, 68), bar, border_radius=4)
        fill_w = int(bar.width * score / 100)
        color = (90, 200, 120) if score > 70 else (255, 200, 60) if score > 40 else (220, 80, 80)
        pygame.draw.rect(self.screen, color, (bar.x, bar.y, fill_w, bar.height), border_radius=4)
        st = self.font.render(f"{score:.1f} / 100", True, COL_TEXT)
        self.screen.blit(st, (card.x + 12, card.y + 50))
        y2 = card.y + 76
        for line in [
            f"Commute   {kpis.avg_commute_min:.2f} min",
            f"Coverage  {kpis.infra_coverage_pct:.1f} %",
            f"Response  {kpis.avg_response_min:.2f} min",
            f"Waste     {kpis.waste_efficiency_pct:.1f} %",
            f"Budget    {kpis.budget_utilization_pct:.1f} %",
        ]:
            self.screen.blit(self.font_small.render(line, True, COL_TEXT),
                             (card.x + 12, y2))
            y2 += 16

        # Footer
        foot_y = HEIGHT - 28
        self.screen.blit(
            self.font_small.render("Dashboard window: events & charts", True, COL_TEXT_DIM),
            (x0 + 14, foot_y),
        )

    # ------------- input handling -------------------
    def _handle_click(self, pos) -> None:
        for key, rect in self._row_rects.items():
            if rect.collidepoint(pos):
                cb = pygame.Rect(rect.x + 12, rect.y + 9, 16, 16)
                if cb.collidepoint(pos):
                    self.layer_visible[key] = not self.layer_visible[key]
                    return
                sl = self._slider_rects[key]
                if sl.collidepoint(pos) or sl.inflate(0, 14).collidepoint(pos):
                    self._dragging_slider = key
                    self._update_slider(key, pos)
                    return
                # click on label area => drilldown
                self.on_drilldown(key)
                return

    def _update_slider(self, key: str, pos) -> None:
        sl = self._slider_rects[key]
        rel = max(0, min(sl.width, pos[0] - sl.x))
        self.layer_opacity[key] = int(255 * rel / sl.width)

    def shutdown(self) -> None:
        pygame.quit()
