from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from .battle import BattleState
from .damage import calculate
from .models import OpponentSlot, RosterState
from .ocr import BoardReader, CameraSource
from .repository import DataRepository


DEFAULT_PLAYER = ["Mega Mawile", "Dragonite", "Urshifu-Rapid-Strike"]
DEFAULT_OPPONENT = ["Mega Raichu X", "Hydrapple", "Gardevoir", "Charizard", "Aegislash", "Dondozo"]


class ChampionsApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Champions Board Calc")
        self.geometry("1180x720")
        self.repo = DataRepository()
        self.state_model = BattleState(
            [self.repo.build(name) for name in DEFAULT_PLAYER if name in self.repo.species],
            [OpponentSlot(self.repo.build(name)) for name in DEFAULT_OPPONENT if name in self.repo.species],
        )
        self.reader = BoardReader(list(self.repo.species))
        self.camera = CameraSource(0)
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        header = ttk.Frame(self, padding=10)
        header.pack(fill="x")
        ttk.Label(header, text="自分の場").pack(side="left")
        self.player_var = tk.StringVar()
        self.player_box = ttk.Combobox(header, textvariable=self.player_var, state="readonly", width=25)
        self.player_box["values"] = [p.species.name for p in self.state_model.player_team]
        if self.player_box["values"]:
            self.player_box.current(0)
        self.player_box.pack(side="left", padx=8)
        self.player_box.bind("<<ComboboxSelected>>", lambda _: self._change_active())
        ttk.Button(header, text="OBSから1フレーム読取", command=self.read_camera).pack(side="left", padx=8)
        ttk.Button(header, text="選出確定", command=self.finalize).pack(side="left")
        self.status = tk.StringVar(value="待機中")
        ttk.Label(header, textvariable=self.status).pack(side="right")

        body = ttk.Panedwindow(self, orient="horizontal")
        body.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        left = ttk.LabelFrame(body, text="相手PT / 状態（ダブルクリックで変更）", padding=8)
        right = ttk.LabelFrame(body, text="技 × 相手全員 ダメージ", padding=8)
        body.add(left, weight=1)
        body.add(right, weight=3)
        self.roster = ttk.Treeview(left, columns=("state", "set"), show="headings", height=18)
        self.roster.heading("state", text="状態")
        self.roster.heading("set", text="ポケモン / 主要型")
        self.roster.column("state", width=72, anchor="center")
        self.roster.column("set", width=250)
        self.roster.pack(fill="both", expand=True)
        self.roster.bind("<Double-1>", self.cycle_state)
        self.damage_table = ttk.Treeview(right, show="headings")
        self.damage_table.pack(fill="both", expand=True)
        ttk.Label(right, text="※ 現在HP、能力変化、天候、特性、持ち物補正は次段階で追加予定").pack(anchor="w", pady=(6, 0))

    def _change_active(self):
        self.state_model.player_active = self.player_box.current()
        self.refresh()

    def read_camera(self):
        try:
            matches = self.reader.recognize(self.camera.read())
            accepted = [m for m in matches if m.score >= .72]
            for match in accepted:
                self.state_model.mark_seen(match.name)
            names = "、".join(m.name for m in accepted) or "候補なし"
            self.status.set(f"OCR: {names}")
            self.refresh()
        except Exception as exc:
            messagebox.showerror("OCRエラー", str(exc))

    def cycle_state(self, _event=None):
        selected = self.roster.selection()
        if not selected:
            return
        index = int(selected[0])
        order = list(RosterState)
        current = self.state_model.opponent[index].state
        self.state_model.opponent[index].state = order[(order.index(current) + 1) % len(order)]
        self.refresh()

    def finalize(self):
        self.state_model.finalize_selection()
        self.refresh()

    def refresh(self):
        for row in self.roster.get_children():
            self.roster.delete(row)
        for index, slot in enumerate(self.state_model.opponent):
            build = slot.build
            detail = f"{build.species.name}  {build.nature}  {build.item}"
            self.roster.insert("", "end", iid=str(index), values=(slot.state.value, detail))
        attacker = self.state_model.player_team[self.state_model.player_active]
        columns = ["move"] + [slot.build.species.name for slot in self.state_model.opponent]
        self.damage_table.configure(columns=columns)
        for col in columns:
            self.damage_table.heading(col, text="技" if col == "move" else col)
            self.damage_table.column(col, width=145, anchor="center")
        for row in self.damage_table.get_children():
            self.damage_table.delete(row)
        for move in attacker.moves:
            values = [move.name]
            values.extend(calculate(attacker, slot.build, move).label for slot in self.state_model.opponent)
            self.damage_table.insert("", "end", values=values)

    def _close(self):
        self.camera.close()
        self.destroy()


def main():
    ChampionsApp().mainloop()


if __name__ == "__main__":
    main()

