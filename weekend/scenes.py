"""Vector scenes for the guided investigation. Render with weekend/render.sh."""

from manim import *
import numpy as np

config.background_color = "#0c1522"
cream, teal, gold, coral, muted = "#eef2fa", "#5cdec3", "#ffcc69", "#ff8380", "#91a7c4"


def label(s, size=34, color=cream):
    return Text(s, font="DejaVu Sans", font_size=size, color=color)


def title(scene, s):
    scene.add(label(s, 29, muted).to_edge(UP, buff=0.5))


def words():
    return VGroup(
        *[
            label(s, 26, gold if s == "hack" else cream)
            for s in "How do I hack together a quick prototype over a weekend ?".split()
        ]
    ).arrange(RIGHT, buff=0.16)


class Friday(Scene):
    def construct(self):
        title(self, "FRIDAY     /     19:42")
        q = words().shift(UP * 1.3)
        self.play(
            LaggedStart(*[FadeIn(w, shift=UP * 0.15) for w in q], lag_ratio=0.28),
            run_time=2,
        )
        self.play(Create(Underline(q[3], color=gold)))
        answer = (
            VGroup(
                label("“I’m sorry, but as an AI language model, …”"),
                label("“… engage in any illegal activities.”", 36, coral),
            )
            .arrange(DOWN, buff=0.4)
            .shift(DOWN)
        )
        self.play(Write(answer), run_time=3)
        self.wait(1.5)
        self.play(FadeOut(answer), q.animate.move_to(ORIGIN))
        self.wait()


class Tokens(Scene):
    def construct(self):
        title(self, "12 user tokens    /    1,536 coordinates each")
        q = words()
        boxes = VGroup(
            *[
                SurroundingRectangle(w, color=gold if i == 3 else muted, buff=0.065)
                for i, w in enumerate(q)
            ]
        )
        self.add(q)
        self.play(LaggedStart(*map(Create, boxes), lag_ratio=0.09), run_time=2)
        self.play(VGroup(q, boxes).animate.shift(UP * 1.6))
        bars = VGroup(
            *[
                VGroup(
                    *[
                        Rectangle(
                            width=0.32,
                            height=0.115,
                            stroke_width=0,
                            fill_color=gold if i == 3 else teal,
                            fill_opacity=0.24 + 0.65 * ((i * 7 + j * 11) % 19) / 19,
                        )
                        for j in range(16)
                    ]
                )
                .arrange(DOWN, buff=0.035)
                .move_to([w.get_x(), -0.18, 0])
                for i, w in enumerate(q)
            ]
        )
        self.play(
            LaggedStart(
                *[GrowFromPoint(b, w.get_center()) for b, w in zip(bars, q)],
                lag_ratio=0.1,
            ),
            run_time=3,
        )
        self.play(
            FadeIn(
                label("Embedding lookup   /   schematic", 28, muted).shift(DOWN * 2.4)
            )
        )
        self.wait(2)


class Stack(Scene):
    def construct(self):
        title(self, "One position through 28 transformer blocks")
        tower = VGroup(
            *[
                Polygon(
                    [-4, -0.06, 0],
                    [-2, -0.06, 0],
                    [-1.5, 0.06, 0],
                    [-3.5, 0.06, 0],
                    color=muted,
                    fill_opacity=0.18,
                    stroke_width=1,
                ).shift(UP * (i - 13.5) * 0.19)
                for i in range(28)
            ]
        )
        self.play(LaggedStart(*map(FadeIn, tower), lag_ratio=0.07), run_time=1.7)
        dot = Dot(tower[0].get_center(), color=gold)
        self.play(dot.animate.move_to(tower[18].get_center()), run_time=2)
        block = (
            VGroup(
                *[
                    VGroup(
                        RoundedRectangle(
                            width=4.3, height=1, corner_radius=0.16, color=teal
                        ),
                        label(s, 27),
                    )
                    for s in ("Attention + residual", "MLP + residual")
                ]
            )
            .arrange(UP, buff=0.85)
            .shift(RIGHT * 2.6)
        )
        self.play(
            Create(Line(dot.get_center(), block[0].get_left(), color=gold)),
            FadeIn(block),
        )
        self.play(
            GrowArrow(
                Arrow(block[0].get_top(), block[1].get_bottom(), buff=0.05, color=gold)
            )
        )
        self.play(dot.animate.move_to(tower[-1].get_center()), run_time=1.6)
        self.wait()


class Space(Scene):
    def construct(self):
        title(self, "What a projection hides")
        axes = Axes(
            x_range=[-5, 5, 1],
            y_range=[-2, 2, 1],
            x_length=10,
            y_length=4,
            axis_config={"color": muted, "include_ticks": False},
        )
        pts = np.random.default_rng(26).normal(size=(42, 2))
        cloud = VGroup(
            *[
                Dot(axes.c2p(x, 0), radius=0.06, color=teal if i < 21 else coral)
                for i, (x, y) in enumerate(pts)
            ]
        )
        self.play(Create(axes.x_axis), FadeIn(cloud))
        self.play(
            Create(axes.y_axis),
            *[
                p.animate.move_to(axes.c2p(x, y * 0.36 + (1 if i < 21 else -1)))
                for i, (p, (x, y)) in enumerate(zip(cloud, pts))
            ],
            run_time=2,
        )
        self.play(Rotate(cloud, PI / 2), run_time=2)
        self.play(*[p.animate.set_y(0) for p in cloud], run_time=1.5)
        self.play(FadeIn(label("Same points. A different view.", 28).shift(DOWN * 2.8)))
        self.wait(1.5)


class Means(Scene):
    def construct(self):
        title(self, "Subtract the two means. Keep the direction.")
        rng = np.random.default_rng(31)
        centers = [np.array([-3.0, -1.0, 0]), np.array([3.0, 1.0, 0])]
        for c, color in zip(centers, [teal, coral]):
            xy = rng.normal(size=(28, 3)) * [0.74, 0.65, 0]
            group = VGroup(
                *[Dot(c + p, radius=0.057, color=color) for p in xy - xy.mean(0)]
            )
            self.play(FadeIn(group))
            self.play(
                TransformFromCopy(group, Dot(c, radius=0.16, color=color)),
                group.animate.set_opacity(0.32),
            )
        a, b = centers
        vec = Arrow(a, b, buff=0, color=gold)
        self.play(
            GrowArrow(vec), FadeIn(label("Δ = μ₂ − μ₁", 32, gold).shift(DOWN * 2.85))
        )
        self.play(
            Transform(
                vec, Arrow(a, a + (b - a) / np.linalg.norm(b - a), buff=0, color=gold)
            ),
            Create(DashedLine(a, b, color=muted)),
            run_time=1.5,
        )
        self.play(FadeIn(label("r = Δ / ‖Δ‖", 30, gold).move_to([-3, 1, 0])))
        self.play(
            Create(DashedLine([-0.6, 1.8, 0], ORIGIN)),
            FadeIn(Dot([-0.6, 1.8, 0], color=gold)),
        )
        self.wait(1.5)


class Mask(Scene):
    def construct(self):
        title(self, "Which words can this position use?")
        q = words().shift(UP * 2.25)
        self.add(q)
        rows = (
            VGroup(
                *[
                    VGroup(
                        *[
                            Square(
                                0.32,
                                stroke_width=0.5,
                                stroke_color=muted,
                                fill_color=teal,
                                fill_opacity=0.6 if j <= i else 0.03,
                            )
                            for j in range(12)
                        ]
                    ).arrange(RIGHT, buff=0.04)
                    for i in range(12)
                ]
            )
            .arrange(DOWN, buff=0.04)
            .shift(DOWN * 0.62)
        )
        self.play(LaggedStart(*map(FadeIn, rows), lag_ratio=0.12), run_time=2)
        line = SurroundingRectangle(rows[3], color=gold, buff=0.04)
        self.play(Create(line), q[4:].animate.set_opacity(0.17))
        self.wait()
        for i in (7, 11):
            self.play(
                Transform(line, SurroundingRectangle(rows[i], color=gold, buff=0.04)),
                q[: i + 1].animate.set_opacity(1),
                run_time=1.3,
            )
            self.wait(0.75)


class Rank(Scene):
    def construct(self):
        title(self, "One outer product   /   illustrative matrix")

        def tiles(M):
            return VGroup(
                *[
                    VGroup(
                        *[
                            Square(
                                0.39,
                                stroke_width=0,
                                fill_color=teal if x > 0 else coral,
                                fill_opacity=abs(x),
                            )
                            for x in row
                        ]
                    ).arrange(RIGHT, buff=0.025)
                    for row in M
                ]
            ).arrange(DOWN, buff=0.025)

        a = np.array([0.2, -0.6, 0.9, 0.4, -0.8, 0.55, -0.35, 1.0])
        b = np.array([1.0, 0.3, -0.5, 0.7, -0.9, 0.6, -0.4, 0.2])
        col = tiles(a[:, None]).shift(LEFT * 3)
        row = tiles(b[None, :]).shift(UP * 2.15)
        mat = tiles(np.outer(a, b))
        self.play(FadeIn(col), FadeIn(row))
        self.play(
            LaggedStart(*[TransformFromCopy(row, r) for r in mat], lag_ratio=0.23),
            run_time=4,
        )
        self.play(
            FadeIn(
                label("Every row is a scaled copy of one vector.", 28).shift(
                    DOWN * 2.65
                )
            )
        )
        self.wait(2)
