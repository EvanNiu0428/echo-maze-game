import tkinter as tk
import math
import random


class EchoMazeApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Echo Maze: Combat Edition")
        self.root.geometry("900x650")
        self.root.configure(bg="#0a0a1a")
        self.root.resizable(False, False)

        # 动画参数
        self.particles = []
        self.angle = 0
        self.title_scale = 1.0
        self.title_direction = 1
        self.button_glow = 0
        self.animating = True
        self.current_page = None  # "main" or "combat"

        self.show_main_page()

    # ========== 页面切换 ==========
    def clear_root(self):
        """清空 root 下所有 widget"""
        for widget in self.root.winfo_children():
            widget.destroy()

    def show_main_page(self):
        self.animating = False
        self.clear_root()
        self.current_page = "main"
        self.particles.clear()
        self.angle = 0
        self.title_scale = 1.0
        self.title_direction = 1
        self.button_glow = 0
        self.build_main_page()
        self.animating = True
        self.animate_loop()

    def show_combat_page(self):
        self.animating = False
        self.clear_root()
        self.current_page = "combat"
        self.build_combat_page()

    # ========== 主页面 ==========
    def build_main_page(self):
        # Canvas
        self.canvas = tk.Canvas(
            self.root, bg="#0a0a1a",
            highlightthickness=0, width=900, height=650
        )
        self.canvas.place(x=0, y=0)

        # 粒子
        for _ in range(60):
            self.spawn_particle()

        # 标题
        self.title_text = self.canvas.create_text(
            450, 200,
            text="Echo Maze",
            font=("Arial Black", 64, "bold"),
            fill="#00e5ff",
            anchor="center"
        )
        self.subtitle_text = self.canvas.create_text(
            450, 275,
            text="Combat Edition",
            font=("Arial", 36, "bold italic"),
            fill="#ff4081",
            anchor="center"
        )

        # 按钮光晕
        self.btn_glow = self.canvas.create_oval(
            300, 370, 600, 470,
            fill="#0a1a2a", outline="", width=0
        )

        # 按钮主体
        self.btn_bg = self.canvas.create_rectangle(
            310, 380, 590, 460,
            fill="#1a1a3e",
            outline="#00e5ff",
            width=3,
        )

        # 按钮文字
        self.btn_text = self.canvas.create_text(
            450, 420,
            text="PRESS THE BUTTON",
            font=("Arial Black", 18, "bold"),
            fill="#ffffff",
            anchor="center"
        )

        # 绑定点击
        for tag in (self.btn_bg, self.btn_text, self.btn_glow):
            self.canvas.tag_bind(tag, "<Button-1>", lambda e: self.show_combat_page())
            self.canvas.tag_bind(tag, "<Enter>", self.on_btn_enter)
            self.canvas.tag_bind(tag, "<Leave>", self.on_btn_leave)

    def on_btn_enter(self, event):
        if self.current_page == "main":
            self.canvas.itemconfig(self.btn_bg, fill="#2a2a5e", outline="#ff4081")

    def on_btn_leave(self, event):
        if self.current_page == "main":
            self.canvas.itemconfig(self.btn_bg, fill="#1a1a3e", outline="#00e5ff")

    # ========== 粒子动画 ==========
    def spawn_particle(self):
        x = random.randint(0, 900)
        y = random.randint(0, 650)
        size = random.randint(2, 6)
        speed_x = random.uniform(-1.5, 1.5)
        speed_y = random.uniform(-1.5, 1.5)
        life = random.randint(80, 200)
        color = random.choice(["#00e5ff", "#ff4081", "#7c4dff", "#00e676", "#ffab00"])
        pid = self.canvas.create_oval(
            x - size, y - size, x + size, y + size,
            fill=color, outline="", width=0
        )
        self.particles.append({
            "id": pid, "x": x, "y": y,
            "speed_x": speed_x, "speed_y": speed_y,
            "life": life, "max_life": life,
            "color": color, "size": size
        })

    def update_particles(self):
        if not hasattr(self, 'canvas'):
            return
        try:
            for p in self.particles[:]:
                p["x"] += p["speed_x"]
                p["y"] += p["speed_y"]
                p["life"] -= 1

                if p["life"] <= 0:
                    self.canvas.delete(p["id"])
                    self.particles.remove(p)
                    continue

                if p["x"] < 0 or p["x"] > 900:
                    p["speed_x"] *= -1
                if p["y"] < 0 or p["y"] > 650:
                    p["speed_y"] *= -1

                alpha = p["life"] / p["max_life"]
                s = p["size"] * alpha
                self.canvas.coords(p["id"],
                                   p["x"] - s, p["y"] - s,
                                   p["x"] + s, p["y"] + s)

            if len(self.particles) < 60:
                self.spawn_particle()
        except tk.TclError:
            pass

    def update_title(self):
        if not hasattr(self, 'canvas'):
            return
        try:
            self.angle += 0.03
            self.title_scale += 0.003 * self.title_direction
            if self.title_scale > 1.06 or self.title_scale < 1.0:
                self.title_direction *= -1

            scale = self.title_scale
            offset = math.sin(self.angle * 2) * 5
            self.canvas.itemconfig(self.title_text, font=("Arial Black", int(64 * scale), "bold"))
            self.canvas.coords(self.title_text, 450, 200 + offset)

            r = int(0 + math.sin(self.angle) * 30 + 30)
            g = int(229 - math.sin(self.angle + 1) * 50)
            b = int(255 - math.sin(self.angle + 2) * 30)
            color = f"#{max(0,min(255,r)):02x}{max(0,min(255,g)):02x}{max(0,min(255,b)):02x}"
            self.canvas.itemconfig(self.title_text, fill=color)
        except tk.TclError:
            pass

    def update_button(self):
        if not hasattr(self, 'canvas'):
            return
        try:
            self.button_glow += 0.04
            glow_size = 15 + math.sin(self.button_glow) * 10
            glow_intensity = int(10 + math.sin(self.button_glow) * 8)
            r = glow_intensity
            g_val = 229 - glow_intensity * 3
            b_val = 255 - glow_intensity * 2
            color = f"#{max(0,min(255,r)):02x}{max(0,min(255,g_val)):02x}{max(0,min(255,b_val)):02x}"
            self.canvas.coords(self.btn_glow,
                               310 - glow_size, 380 - glow_size,
                               590 + glow_size, 460 + glow_size)
            self.canvas.itemconfig(self.btn_glow, fill=color, outline="", width=0)
        except tk.TclError:
            pass

    def animate_loop(self):
        if not self.animating or self.current_page != "main":
            return
        self.update_particles()
        self.update_title()
        self.update_button()
        self.root.after(30, self.animate_loop)

    # ========== 战斗页面 ==========
    def build_combat_page(self):
        frame = tk.Frame(self.root, bg="#0d0d2b")
        frame.place(relwidth=1, relheight=1)

        combat_canvas = tk.Canvas(
            frame, bg="#0d0d2b",
            highlightthickness=0, width=900, height=650
        )
        combat_canvas.place(x=0, y=0)

        # 战斗页标题
        combat_canvas.create_text(
            450, 80,
            text="COMBAT ARENA",
            font=("Arial Black", 48, "bold"),
            fill="#ff4081",
            anchor="center"
        )

        # 玩家区域
        combat_canvas.create_rectangle(
            50, 400, 350, 580,
            fill="#1a1a3e", outline="#00e5ff", width=3
        )
        combat_canvas.create_text(
            200, 440,
            text="PLAYER",
            font=("Arial Black", 20, "bold"),
            fill="#00e5ff",
            anchor="center"
        )

        # 玩家 HP 条背景
        combat_canvas.create_rectangle(80, 470, 320, 495, fill="#333", outline="")
        # 玩家 HP 条填充
        combat_canvas.create_rectangle(80, 470, 320, 495, fill="#00e676", outline="")
        combat_canvas.create_text(
            200, 483,
            text="HP: 100/100",
            font=("Arial", 13, "bold"),
            fill="#ffffff",
            anchor="center"
        )

        # 玩家属性
        attrs = ["ATK: 25", "DEF: 15", "SPD: 10"]
        for i, attr in enumerate(attrs):
            combat_canvas.create_text(
                200, 520 + i * 22,
                text=attr,
                font=("Arial", 12),
                fill="#b0bec5",
                anchor="center"
            )

        # 敌人区域
        combat_canvas.create_rectangle(
            550, 150, 850, 330,
            fill="#2a0a0a", outline="#ff4081", width=3
        )
        combat_canvas.create_text(
            700, 190,
            text="ENEMY",
            font=("Arial Black", 20, "bold"),
            fill="#ff4081",
            anchor="center"
        )

        # 敌人 HP 条
        combat_canvas.create_rectangle(580, 220, 820, 245, fill="#333", outline="")
        combat_canvas.create_rectangle(580, 220, 820, 245, fill="#ff5252", outline="")
        combat_canvas.create_text(
            700, 233,
            text="HP: 80/80",
            font=("Arial", 13, "bold"),
            fill="#ffffff",
            anchor="center"
        )

        # 战斗按钮
        actions = [("⚔  ATTACK", "#ff5252"), ("🛡  DEFEND", "#448aff"),
                   ("✨  SKILL", "#ffab00"), ("🏃  ESCAPE", "#69f0ae")]
        for i, (text, color) in enumerate(actions):
            btn = tk.Button(
                frame,
                text=text,
                font=("Arial Black", 13, "bold"),
                fg="#ffffff",
                bg=color,
                activebackground="#ffffff",
                activeforeground=color,
                relief="flat",
                width=16, height=2,
                cursor="hand2",
                command=lambda t=text: self.combat_action(t, log_widget)
            )
            btn.place(x=50 + i * 205, y=600)

        # 战斗日志
        log_frame = tk.Frame(frame, bg="#0d0d2b")
        log_frame.place(x=50, y=140, width=800, height=240)

        log_widget = tk.Text(
            log_frame,
            bg="#0d0d2b",
            fg="#b0bec5",
            font=("Consolas", 11),
            insertbackground="#00e5ff",
            relief="flat",
            borderwidth=0,
            state="disabled",
            wrap="word"
        )
        log_widget.pack(fill="both", expand=True, padx=5, pady=5)

        self.append_log(log_widget, "⚡ Welcome to Echo Maze: Combat Edition!")
        self.append_log(log_widget, "─" * 50)

        # 返回按钮
        back_btn = tk.Button(
            frame,
            text="← BACK TO MENU",
            font=("Arial Black", 11, "bold"),
            fg="#00e5ff",
            bg="#1a1a3e",
            activebackground="#00e5ff",
            activeforeground="#0a0a1a",
            relief="flat",
            cursor="hand2",
            command=self.show_main_page
        )
        back_btn.place(x=750, y=25)

    def append_log(self, log_widget, msg):
        log_widget.config(state="normal")
        log_widget.insert("end", msg + "\n")
        log_widget.see("end")
        log_widget.config(state="disabled")

    def combat_action(self, action, log_widget):
        self.append_log(log_widget, f">> You chose: {action}")
        self.append_log(log_widget, f"   Dealing damage to enemy...")
        self.append_log(log_widget, f"   Enemy counterattacks!")
        self.append_log(log_widget, "─" * 50)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    app = EchoMazeApp()
    app.run()
