"""
小红书数学题 - 裁剪工具（多选框 + 批量保存 + 选框可微调）

操作：
1. 框选题目 → 自动锁定并编号
2. 点击已框选的矩形 → 进入编辑模式（显示拖动手柄）
3. 拖动手柄调整大小 / 拖动矩形移动位置
4. 全部调好后点「批量保存」
"""

import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk
import os

IMG_DIR = 'F:/reasonix-work/pingyin-word-wanfu-6.11'
OUT_DIR = os.path.join(IMG_DIR, '裁剪题目_手动')
os.makedirs(OUT_DIR, exist_ok=True)

image_files = []
for prefix in ['小红书_图', '小红书2_图', '芯芯麻麻_图', '荷包蛋_图',
               '小学资料_图', '长清_图', '孙老师_图']:
    files = sorted([f for f in os.listdir(IMG_DIR)
                    if f.startswith(prefix) and f.endswith('.jpg')])
    image_files.extend(files)

HANDLE_SIZE = 8  # 手柄大小


class MultiCropTool:
    def __init__(self, root):
        self.root = root
        self.root.title("题目裁剪工具 — 框选→微调→批量保存")
        self.root.geometry("1200x900")

        self.idx = 0
        self.img = None
        self.tk_img = None
        self.scale = 1.0
        self.display_w = 1000

        # 选框数据
        self.rects = []           # [(x1,y1,x2,y2), ...] 原图坐标
        self.rect_ids = []        # canvas矩形id
        self.label_ids = []       # 编号文字id
        self.handle_ids = []      # 手柄id（编辑模式时显示）

        # 绘画状态
        self.drawing = False
        self.draw_start = None
        self.temp_rect_id = None

        # 编辑状态
        self.editing_idx = -1     # 正在编辑第几个选框
        self.drag_mode = None     # 'move' | 'handle_tl' | 'handle_tr' | 'handle_bl' | 'handle_br'
        self.drag_offset = None

        self.crop_count = 0
        self.total = len(image_files)

        # ====== 顶部 ======
        top = ttk.Frame(root)
        top.pack(fill='x', padx=10, pady=5)

        ttk.Button(top, text="← 上一张", command=self.prev_img).pack(side='left', padx=5)
        self.title_label = ttk.Label(top, text="")
        self.title_label.pack(side='left', padx=20)
        ttk.Button(top, text="下一张 →", command=self.next_img).pack(side='left', padx=5)

        ttk.Separator(top, orient='vertical').pack(side='left', fill='y', padx=10)

        ttk.Button(top, text="📥 批量保存全部", command=self.batch_save).pack(side='left', padx=5)
        ttk.Button(top, text="↩ 撤销上一个", command=self.undo_last).pack(side='left', padx=5)
        ttk.Button(top, text="🗑 清空全部", command=self.clear_all).pack(side='left', padx=5)

        self.status_label = ttk.Label(top, text="状态：拖拽框选题目 → 点击选框可微调")
        self.status_label.pack(side='right', padx=10)

        # ====== 图片 ======
        cf = ttk.Frame(root)
        cf.pack(fill='both', expand=True, padx=10, pady=5)

        self.canvas = tk.Canvas(cf, bg='#e8e8e8', cursor='crosshair')
        vbar = ttk.Scrollbar(cf, orient='vertical', command=self.canvas.yview)
        hbar = ttk.Scrollbar(cf, orient='horizontal', command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=vbar.set, xscrollcommand=hbar.set)

        self.canvas.grid(row=0, column=0, sticky='nsew')
        vbar.grid(row=0, column=1, sticky='ns')
        hbar.grid(row=1, column=0, sticky='ew')
        cf.grid_rowconfigure(0, weight=1)
        cf.grid_columnconfigure(0, weight=1)

        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<Motion>", self.on_mouse_move)
        self.canvas.bind("<Button-3>", self.on_right_click)  # 右键取消编辑

        # ====== 底部 ======
        bottom = ttk.Frame(root)
        bottom.pack(fill='x', padx=10, pady=5)
        self.coord_label = ttk.Label(bottom, text="坐标: (—, —)")
        self.coord_label.pack(side='left', padx=5)
        self.rect_count_label = ttk.Label(bottom, text="已框选: 0 题")
        self.rect_count_label.pack(side='left', padx=20)
        self.count_label = ttk.Label(bottom, text="累计裁剪: 0 张")
        self.count_label.pack(side='right', padx=5)

        self.load_image()

    # ========== 图片加载 ==========
    def load_image(self):
        if self.idx < 0 or self.idx >= self.total:
            return
        fname = image_files[self.idx]
        fpath = os.path.join(IMG_DIR, fname)
        self.img = Image.open(fpath)
        w, h = self.img.size
        self.scale = self.display_w / w
        dh = int(h * self.scale)
        resized = self.img.resize((self.display_w, dh), Image.LANCZOS)
        self.tk_img = ImageTk.PhotoImage(resized)

        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor='nw', image=self.tk_img)
        self.canvas.config(scrollregion=(0, 0, self.display_w, dh),
                           width=min(self.display_w, 1100),
                           height=min(dh, 700))

        self.rects = []
        self.rect_ids = []
        self.label_ids = []
        self.handle_ids = []
        self.drawing = False
        self.draw_start = None
        self.temp_rect_id = None
        self.editing_idx = -1
        self.drag_mode = None
        self.drag_offset = None

        self.title_label.config(text=f"第 {self.idx+1}/{self.total} 张 — {fname}")
        self.status_label.config(text="拖拽框选题目 → 点击选框可微调大小位置")
        self.rect_count_label.config(text="已框选: 0 题")
        self.count_label.config(text=f"累计裁剪: {self.crop_count} 张")

    # ========== 坐标转换 ==========
    def to_canvas(self, ix, iy):
        return int(ix * self.scale), int(iy * self.scale)

    def to_img(self, cx, cy):
        return int(cx / self.scale), int(cy / self.scale)

    # ========== 重绘所有选框 ==========
    def redraw_rects(self):
        # 删除旧的
        for rid in self.rect_ids:
            self.canvas.delete(rid)
        for lid in self.label_ids:
            self.canvas.delete(lid)
        for hid in self.handle_ids:
            self.canvas.delete(hid)
        self.rect_ids = []
        self.label_ids = []
        self.handle_ids = []

        for i, (ix1, iy1, ix2, iy2) in enumerate(self.rects):
            cx1, cy1 = self.to_canvas(ix1, iy1)
            cx2, cy2 = self.to_canvas(ix2, iy2)

            is_editing = (i == self.editing_idx)

            outline_clr = '#0066ff' if is_editing else '#00cc00'
            width = 3 if is_editing else 2
            dash = (4, 2) if is_editing else None

            rid = self.canvas.create_rectangle(
                cx1, cy1, cx2, cy2,
                outline=outline_clr, width=width, dash=dash)
            self.rect_ids.append(rid)

            # 编号
            lid = self.canvas.create_text(
                cx1 + 5, cy1 + 5, anchor='nw',
                text=f"第{i+1}题", fill='#cc0000',
                font=('Arial', 13, 'bold'))
            self.label_ids.append(lid)

            # 编辑模式：显示4个角的手柄
            if is_editing:
                handles = [
                    (cx1, cy1), (cx2, cy1),
                    (cx1, cy2), (cx2, cy2)
                ]
                for hx, hy in handles:
                    hid = self.canvas.create_rectangle(
                        hx - HANDLE_SIZE//2, hy - HANDLE_SIZE//2,
                        hx + HANDLE_SIZE//2, hy + HANDLE_SIZE//2,
                        fill='white', outline='#0066ff', width=2)
                    self.handle_ids.append(hid)

    # ========== 鼠标事件 ==========
    def on_press(self, event):
        cx = int(self.canvas.canvasx(event.x))
        cy = int(self.canvas.canvasy(event.y))

        # 如果正在编辑，检查是否点击了手柄或选框
        if self.editing_idx >= 0 and self.editing_idx < len(self.rects):
            ix1, iy1, ix2, iy2 = self.rects[self.editing_idx]
            ecx1, ecy1 = self.to_canvas(ix1, iy1)
            ecx2, ecy2 = self.to_canvas(ix2, iy2)

            # 检查4个角手柄
            margin = HANDLE_SIZE + 4
            handles_rects = [
                ('handle_tl', ecx1 - margin, ecy1 - margin, ecx1 + margin, ecy1 + margin),
                ('handle_tr', ecx2 - margin, ecy1 - margin, ecx2 + margin, ecy1 + margin),
                ('handle_bl', ecx1 - margin, ecy2 - margin, ecx1 + margin, ecy2 + margin),
                ('handle_br', ecx2 - margin, ecy2 - margin, ecx2 + margin, ecy2 + margin),
            ]
            for mode, hx1, hy1, hx2, hy2 in handles_rects:
                if hx1 <= cx <= hx2 and hy1 <= cy <= hy2:
                    self.drag_mode = mode
                    self.drag_offset = (cx, cy)
                    return

            # 点击选框内部 → 拖动移动
            if ecx1 <= cx <= ecx2 and ecy1 <= cy <= ecy2:
                self.drag_mode = 'move'
                self.drag_offset = (cx, cy)
                return

            # 点击外部 → 取消编辑
            self.editing_idx = -1
            self.redraw_rects()

        # 检查是否点击了某个已存在的选框（进入编辑）
        for i, (ix1, iy1, ix2, iy2) in enumerate(self.rects):
            cx1, cy1 = self.to_canvas(ix1, iy1)
            cx2, cy2 = self.to_canvas(ix2, iy2)
            if cx1 <= cx <= cx2 and cy1 <= cy <= cy2:
                self.editing_idx = i
                self.redraw_rects()
                self.status_label.config(text=f"编辑第{i+1}题：拖动手柄调整大小，拖动选框移动位置")
                return

        # 都没点击到 → 画新框
        self.draw_start = (cx, cy)
        self.drawing = True
        self.editing_idx = -1
        self.redraw_rects()

    def on_drag(self, event):
        cx = int(self.canvas.canvasx(event.x))
        cy = int(self.canvas.canvasy(event.y))

        if self.drag_mode and self.editing_idx >= 0:
            # 编辑模式：调整选框
            self.edit_rect(cx, cy)
            return

        if self.drawing and self.draw_start:
            if self.temp_rect_id:
                self.canvas.delete(self.temp_rect_id)
            sx, sy = self.draw_start
            self.temp_rect_id = self.canvas.create_rectangle(
                sx, sy, cx, cy,
                outline='#0066ff', width=2, dash=(4, 2))

    def on_release(self, event):
        cx = int(self.canvas.canvasx(event.x))
        cy = int(self.canvas.canvasy(event.y))

        if self.drag_mode:
            self.drag_mode = None
            self.drag_offset = None
            self.redraw_rects()
            return

        if not self.drawing or not self.draw_start:
            return
        self.drawing = False
        sx, sy = self.draw_start

        if abs(cx - sx) < 15 or abs(cy - sy) < 15:
            self.canvas.delete(self.temp_rect_id)
            self.temp_rect_id = None
            self.draw_start = None
            return

        # 转原图坐标
        ix1, iy1 = self.to_img(min(sx, cx), min(sy, cy))
        ix2, iy2 = self.to_img(max(sx, cx), max(sy, cy))

        if self.temp_rect_id:
            self.canvas.delete(self.temp_rect_id)
            self.temp_rect_id = None

        self.rects.append((ix1, iy1, ix2, iy2))
        self.editing_idx = len(self.rects) - 1  # 新画的自动进入编辑
        self.draw_start = None
        self.redraw_rects()
        self.rect_count_label.config(text=f"已框选: {len(self.rects)} 题")
        self.status_label.config(text=f"✅ 第{len(self.rects)}题已添加，可拖动手柄微调")

    def edit_rect(self, cx, cy):
        if self.editing_idx < 0 or self.editing_idx >= len(self.rects):
            return
        ix, iy = self.to_img(cx, cy)
        ix1, iy1, ix2, iy2 = self.rects[self.editing_idx]

        if self.drag_mode == 'move':
            ox, oy = self.drag_offset
            dix, diy = self.to_img(cx - ox, cy - oy)
            self.rects[self.editing_idx] = (ix1 + dix, iy1 + diy, ix2 + dix, iy2 + diy)
            self.drag_offset = (cx, cy)

        elif self.drag_mode == 'handle_tl':
            self.rects[self.editing_idx] = (min(ix, ix2-20), min(iy, iy2-20), ix2, iy2)
        elif self.drag_mode == 'handle_tr':
            self.rects[self.editing_idx] = (ix1, min(iy, iy2-20), max(ix, ix1+20), iy2)
        elif self.drag_mode == 'handle_bl':
            self.rects[self.editing_idx] = (min(ix, ix2-20), iy1, ix2, max(iy, iy1+20))
        elif self.drag_mode == 'handle_br':
            self.rects[self.editing_idx] = (ix1, iy1, max(ix, ix1+20), max(iy, iy1+20))

        self.redraw_rects()
        self.status_label.config(text=f"编辑第{self.editing_idx+1}题：大小 {(ix2-ix1)}×{(iy2-iy1)}px")

    def on_mouse_move(self, event):
        cx = int(self.canvas.canvasx(event.x))
        cy = int(self.canvas.canvasy(event.y))
        ix, iy = self.to_img(cx, cy)
        self.coord_label.config(text=f"坐标: ({ix}, {iy})  文件: {image_files[self.idx]}")

        # 鼠标在手柄上时改变光标
        if self.editing_idx >= 0 and self.editing_idx < len(self.rects):
            ix1, iy1, ix2, iy2 = self.rects[self.editing_idx]
            ecx1, ecy1 = self.to_canvas(ix1, iy1)
            ecx2, ecy2 = self.to_canvas(ix2, iy2)
            m = HANDLE_SIZE + 4
            near_handle = False
            for hx, hy in [(ecx1, ecy1), (ecx2, ecy1), (ecx1, ecy2), (ecx2, ecy2)]:
                if abs(cx - hx) <= m and abs(cy - hy) <= m:
                    near_handle = True
                    break
            self.canvas.config(cursor='fleur' if near_handle else 'crosshair')

    def on_right_click(self, event):
        """右键取消编辑"""
        self.editing_idx = -1
        self.drag_mode = None
        self.redraw_rects()
        self.status_label.config(text="编辑已取消")

    # ========== 操作 ==========
    def batch_save(self):
        if not self.rects:
            messagebox.showwarning("提示", "还没有框选任何题目！")
            return

        fname = image_files[self.idx]
        base = fname.replace('.jpg', '')
        existing = [f for f in os.listdir(OUT_DIR)
                    if f.startswith(base) and f.endswith('.png')]
        start_num = len(existing) + 1

        saved = []
        for i, (x1, y1, x2, y2) in enumerate(self.rects):
            cropped = self.img.crop((x1, y1, x2, y2))
            out_name = f"{base}_Q{start_num + i}.png"
            out_path = os.path.join(OUT_DIR, out_name)
            cropped.save(out_path)
            saved.append(out_name)

        self.crop_count += len(self.rects)
        self.count_label.config(text=f"累计裁剪: {self.crop_count} 张")

        # 标记为已保存
        for rid in self.rect_ids:
            self.canvas.itemconfig(rid, outline='#888888', dash=(2, 2))
        for lid in self.label_ids:
            self.canvas.itemconfig(lid, fill='#888888')
        self.editing_idx = -1
        self.redraw_rects()

        msg = f"✅ 保存完成！共 {len(saved)} 道题"
        messagebox.showinfo("保存成功", msg)
        self.status_label.config(text=f"已保存 {len(saved)} 题，继续框选或点下一张")

    def undo_last(self):
        if not self.rects:
            return
        self.rects.pop()
        self.editing_idx = -1
        self.redraw_rects()
        self.rect_count_label.config(text=f"已框选: {len(self.rects)} 题")
        self.status_label.config(text=f"已撤销，当前 {len(self.rects)} 题")

    def clear_all(self):
        self.rects = []
        self.editing_idx = -1
        self.redraw_rects()
        self.rect_count_label.config(text="已框选: 0 题")
        self.status_label.config(text="全部清空，重新框选")

    def prev_img(self):
        if self.idx > 0:
            self.idx -= 1
            self.load_image()

    def next_img(self):
        if self.idx < self.total - 1:
            self.idx += 1
            self.load_image()
        else:
            messagebox.showinfo("完成",
                f"所有图片处理完成！\n累计裁剪: {self.crop_count} 道题\n保存位置：{OUT_DIR}")


if __name__ == '__main__':
    root = tk.Tk()
    app = MultiCropTool(root)
    root.mainloop()
