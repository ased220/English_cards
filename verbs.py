"""Английские слова и неправильные глаголы. Запуск: python verbs.py"""
import json, os, tempfile
from pathlib import Path
from tkinter import messagebox
import random
import tkinter as tk
import re

import sys

BASE = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
SAVE_FILE = BASE / "progress.json"
VERB_KEY = "irregular_verbs"


import csv
import io

FORMATS = {".json", ".txt", ".csv", ".tsv"}
PAGE_SIZE = 5


def read_deck(path):
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".json":
        rows = json.loads(text)
    else:
        first = next((s for s in text.splitlines() if s.strip()), "")
        delimiter = next((d for d in ("\t", ";", "|") if d in first), ",")
        rows = []
        reader = csv.reader(io.StringIO(text), delimiter=delimiter, strict=True)
        for values in reader:
            values = [v.strip() for v in values]
            if not any(values):
                continue
            if not rows and [v.lower() for v in values] in (["word","ipa","translation"],["word","translation"]):
                continue
            if len(values)==2:
                values.insert(1,"")
            if len(values)!=3:
                raise ValueError(f"Строка {reader.line_num}: ожидается слово;транскрипция;перевод")
            rows.append(dict(zip(("word","ipa","translation"),values)))
    if not isinstance(rows,list) or not rows:
        raise ValueError("Нужен непустой список карточек")
    is_verb = isinstance(rows[0],dict) and "forms" in rows[0]
    deck, sounds, phrases = {}, {}, {}
    for index,row in enumerate(rows,1):
        def field(obj, name):
            value = obj.get(name) if isinstance(obj,dict) else None
            if not isinstance(value,str) or not value.strip():
                raise ValueError(f"Карточка {index}: проверьте поле {name}")
            return value.strip()
        translation = field(row,"translation")
        if is_verb:
            forms = row.get("forms")
            if not isinstance(forms,list) or len(forms)!=3:
                raise ValueError(f"Карточка {index}: нужны три формы")
            card = [field(form,"word") for form in forms]+[translation]
            sounds[card[0]] = tuple(field(form,"ipa") for form in forms)
            phrases[card[0]] = tuple(tuple(field(form,k) for k in
                ("meaning","example","example_ru")) for form in forms)
        else:
            word = field(row,"word")
            sound = field(row,"ipa") if path.suffix.lower()==".json" else row["ipa"]
            card = (word,sound,translation)
        if card[0] in deck:
            raise ValueError(f"Карточка {index}: повторяется {card[0]}")
        deck[card[0]] = card
    return deck,sounds,phrases


def load_cards(directory, *, tolerant=False):
    global CARDS, SOUNDS, PHRASES, FILES, ISSUES, VERBS, WORDS, IPA, EXAMPLES, DIRECTORY
    decks, sounds, phrases, files, issues = {}, {}, {}, {}, {}
    directory = Path(directory)
    paths = sorted((p for p in directory.iterdir() if p.is_file()),
                   key=lambda p: (p.stem not in ("A1","A2","B1"),p.name.casefold()))
    for path in paths:
        key = path.stem if path.suffix.lower()==".json" else "file/" + path.name
        if key in files:
            key = path.name
            while key in files:
                key += "#"
        files[key] = path.name
        if path.suffix.lower() not in FORMATS:
            issues[key] = "Поддерживаются JSON, TXT, CSV и TSV"
            continue
        try:
            deck,ipa,examples = read_deck(path)
            if key==VERB_KEY and not ipa:
                raise ValueError("Для irregular_verbs.json нужен формат с тремя формами")
            decks[key] = deck
            if ipa:
                sounds[key],phrases[key] = ipa,examples
        except (OSError,ValueError,csv.Error) as error:
            if not tolerant:
                raise ValueError(f"{path.name}: {error}") from error
            issues[key] = str(error)
    DIRECTORY = directory
    CARDS,SOUNDS,PHRASES,FILES,ISSUES = decks,sounds,phrases,files,issues
    VERBS = list(decks.get(VERB_KEY,{}).values())
    IPA,EXAMPLES = sounds.get(VERB_KEY,{}),phrases.get(VERB_KEY,{})
    WORDS = {k:list(d.values()) for k,d in decks.items() if k not in sounds}


def correct(verb, past, participle):
    past = past.strip().lower()
    if verb[0] == "be":
        pair = re.split(r"[,/;\s]+", past)
        matches = sorted(pair) == ["was", "were"]
    else:
        matches = past == verb[1]
    return matches and participle.strip().lower() == verb[2]


BG, PANEL, LINE = "#101014", "#24242C", "#42424D"
TEXT, MUTED, ACCENT = "#F7FAFA", "#B9C4C9", "#56DDD5"
MINT, CORAL, DARK = "#8FEEBE", "#FF9287", "#17141F"


def fresh(key):
    return dict(order=random.sample(list(CARDS[key]), len(CARDS[key])), part_size=min(10,len(CARDS[key])),
                current_part=1, started=False, known=[], passed=[], sessions={}, results=[])


def groups(state):
    order, size = state["order"], state["part_size"]
    return [order[i:i+size] for i in range(0, len(order), size)]


def validate(data):
    for key, cards in CARDS.items():
        if key in ISSUES:
            continue
        state = data[key]
        if sorted(state["order"]) != sorted(cards) or not 1 <= state["part_size"] <= len(cards):
            raise ValueError("Не совпадает список карточек или размер части")
        parts = groups(state)
        if not 1 <= state["current_part"] <= len(parts):
            raise ValueError("Нет такой части")
        if not isinstance(state["started"], bool) or not isinstance(state["results"], list):
            raise ValueError("Неверный формат категории")
        for result in state["results"]:
            if not isinstance(result, dict) or not {"correct", "answered", "general", "failed"} <= result.keys():
                raise ValueError("Не удалось прочитать результат теста")
        for field in ("known", "passed"):
            if not isinstance(state[field], list) or not set(state[field]) <= cards.keys():
                raise ValueError("Неизвестная карточка")
        for number, record in state["sessions"].items():
            if not 1 <= int(number) <= len(parts):
                raise ValueError("Неверный номер части")
            ids = record["pending"]
            if len(set(ids)) != len(ids) or not set(ids) <= set(parts[int(number)-1]):
                raise ValueError("Неверная очередь")
            if record["review"] and len(ids) != 1:
                raise ValueError("Неверное повторение")
            if not isinstance(record["back"], bool):
                raise ValueError("Неверная сторона карточки")
            q = record.get("quiz")
            if q:
                mode = q["mode"]
                if key not in SOUNDS or mode not in ("question","feedback","failed","passed","summary"):
                    raise ValueError("Неверный режим теста")
                pool = q["questions"]
                if (not pool or not set(pool) <= cards.keys() or not 0 <= q["index"] <= len(pool)
                        or (q["index"] == len(pool)) != (mode in ("passed","summary"))
                        or not 0 <= q["errors"] <= len(pool) or len(q["inputs"]) != 2):
                    raise ValueError("Неверные данные теста")
                if not all(isinstance(q[x], bool) for x in ("general","good")):
                    raise ValueError("Неверный результат теста")


class Progress:
    def __init__(self, path, *, tolerant=False):
        self.path = Path(path)
        self.original = self.path.read_bytes() if self.path.exists() else None
        if self.original is None:
            self.data = {key: fresh(key) for key in CARDS}
            self.save()
        else:
            self.data = json.loads(self.original)
            if not isinstance(self.data,dict):
                raise ValueError("Неверный формат progress.json")
            # Новые карточки добавляем в конец, не сдвигая изученные части.
            changed = False
            for key, deck in CARDS.items():
                if key not in self.data:
                    self.data[key] = fresh(key)
                    changed = True
                    continue
                state = self.data[key]
                order = state["order"]
                changed_type = key not in SOUNDS and any(r.get("quiz") for r in state["sessions"].values())
                if changed_type or not isinstance(order,list) or not order or not set(order) <= deck.keys():
                    if tolerant:
                        ISSUES[key] = "Изменён состав колоды. Верните исходные слова или сбросьте её прогресс."
                        continue
                    raise ValueError(f"{key}: верните исходные названия удалённых или переименованных карточек.")
                added = [name for name in deck if name not in order]
                if added:
                    changed = True
                    random.shuffle(added)
                    old_parts = groups(state)
                    free = state["part_size"] - len(old_parts[-1])
                    record = state["sessions"].get(str(len(old_parts)))
                    if free and record:
                        record["pending"].extend(added[:free])
                        record["review"] = False
                        if record.get("quiz",{}).get("mode")=="passed":
                            record.pop("quiz")
                    order.extend(added)
            validate(self.data)
            if changed:
                self.save()

    def save(self):
        content = json.dumps(self.data, ensure_ascii=False, indent=2).encode("utf-8")
        if content == self.original:
            return
        if (self.path.read_bytes() if self.path.exists() else None) != self.original:
            raise OSError("Файл изменён в другом окне. Закройте лишние окна и откройте программу заново.")
        temp = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as out:
                temp = Path(out.name)
                out.write(content)
                out.flush()
                os.fsync(out.fileno())
            os.replace(temp, self.path)
            self.original = content
        finally:
            if temp and temp.exists():
                temp.unlink()


TESTS = {"question","feedback","passed","summary","failed"}


class Trainer:
    def __init__(self, root, store):
        self.root = root
        root.title("Английский  ·  Карточки")
        root.configure(bg=BG)
        root.minsize(720, 540)
        root.geometry(f"{min(1000, root.winfo_screenwidth())}x{min(820, root.winfo_screenheight()-80)}")
        self.canvas = tk.Canvas(root, bg=BG, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.inputs = [tk.Entry(root, bg="#17171E", fg=TEXT, insertbackground=ACCENT,
                                relief="flat", justify="center", highlightthickness=2,
                                highlightbackground=LINE, highlightcolor=ACCENT,
                                selectbackground=ACCENT, selectforeground=DARK)
                       for _ in range(2)]
        self.section = "home"
        self.store = store
        self.save_error = False
        self.mode = "study"
        self.index = 0
        self.questions = []
        self.good = False
        self.hits = []
        root.protocol("WM_DELETE_WINDOW",self.close)
        for entry in self.inputs:
            entry.bind("<KeyRelease>", lambda event: self.write() if self.section=="verbs" and self.mode=="question" else None)
        self.canvas.bind("<Configure>", self.draw)
        self.canvas.bind("<Button-1>", self.click)
        self.canvas.bind("<Motion>", self.motion)
        for key in ("<Return>", "<KP_Enter>"):
            root.bind(key, self.enter)
        root.bind("<Tab>", self.tab)
        root.bind("<space>", self.flip)
        root.bind("<Escape>", self.escape)
        self.page = 0
        root.bind("<F5>",lambda e:self.refresh())
        root.bind("<MouseWheel>",lambda e:self.move_page(-1 if e.delta>0 else 1))
        root.bind("<Prior>",lambda e:self.move_page(-1))
        root.bind("<Next>",lambda e:self.move_page(1))
        for number in range(1,PAGE_SIZE+1):
            root.bind(str(number), lambda event, n=number: self.choose_number(n))

    def choose_number(self, number):
        if self.section == "home" and number in (1, 2):
            self.select("verbs" if number == 1 else "levels")
        elif self.section == "levels":
            keys = self.page_items()
            if 1 <= number <= len(keys):
                self.choose_level(keys[number-1])

    def choose_level(self, level):
        if level in ISSUES:
            if level in CARDS:
                if not messagebox.askyesno(FILES[level],ISSUES[level]+"\nСбросить прогресс только этой колоды?",parent=self.root):
                    return
                self.store.data[level] = fresh(level)
                del ISSUES[level]
            else:
                messagebox.showerror(FILES[level],ISSUES[level],parent=self.root)
                return
        self.open_category(level)

    def levels(self):
        self.select("levels")

    def select(self, section):
        if section == "verbs":
            if VERB_KEY in FILES:
                self.choose_level(VERB_KEY)
            else:
                self.levels()
            return
        self.write()
        self.section = section
        self.root.focus_set()
        if section=="levels":
            self.refresh()
        self.draw()

    def home(self):
        self.select("home")

    def write(self):
        if self.section in ("verbs", "words"):
            record = self.record
            record.update(pending=[row[0] for row in self.pending], back=self.back,
                          review=(self.previous if self.mode in TESTS else self.mode)=="review")
            if self.mode in TESTS:
                record["quiz"] = dict(mode=self.mode, general=self.general,
                    questions=[row[0] for row in self.questions], index=self.index,
                    errors=self.errors, good=self.good, inputs=[field.get() for field in self.inputs])
            else:
                record.pop("quiz", None)
        try:
            self.store.save()
            self.save_error = False
            return True
        except OSError as error:
            if not self.save_error:
                self.save_error = True
                messagebox.showerror("Прогресс не сохранён", str(error), parent=self.root)
            return False

    def close(self):
        if self.write() or messagebox.askyesno("Выход", "Сохранение не удалось. Закрыть без сохранения?",parent=self.root):
            self.root.destroy()

    def open_category(self, key):
        self.write()
        self.level = key
        self.state = self.store.data[key]
        self.parts = groups(self.state)
        self.size = self.state["part_size"]
        self.part = self.state["current_part"]-1
        self.section = "overview"
        if self.state["started"]:
            self.draw()
        else:
            self.open_settings()

    def overview(self):
        self.select("overview")

    def open_settings(self, picker=False):
        self.write()
        self.section = "picker" if picker else "settings"
        self.notice = ""
        entry = self.inputs[0]
        entry.delete(0, "end")
        entry.insert(0, str(self.part+1 if picker else self.size))
        self.draw()
        entry.focus_set()
        entry.selection_range(0, "end")

    def apply_size(self):
        picker = self.section=="picker"
        limit = len(self.parts) if picker else len(self.state["order"])
        value = self.inputs[0].get().strip()
        if not value.isdecimal() or len(value)>max(3,len(str(limit))) or not 1 <= int(value) <= limit:
            self.notice = f"Введите целое число от 1 до {limit}"
            self.draw()
            return
        number = int(value)
        if picker:
            self.part = number-1
        elif number != self.size:
            records = self.state["sessions"]
            if any(r.get("quiz",{}).get("mode") in ("question","feedback","failed") for r in records.values()):
                if not messagebox.askyesno("Изменить размер?", "Незавершённые тесты закроются. Изученные слова сохранятся.", parent=self.root):
                    return
            old = records.get(str(self.part+1), {})
            anchor = (old.get("pending") or self.parts[self.part])[0]
            self.state["part_size"] = self.size = number
            self.part = self.state["order"].index(anchor)//number
            self.parts = groups(self.state)
            records.clear()
            queue = [w for w in self.parts[self.part] if w not in self.state["known"]]
            if anchor in queue:
                queue.remove(anchor)
                queue.insert(0, anchor)
            records[str(self.part+1)] = dict(pending=queue, back=old.get("back",False),review=False)
        self.load_part()

    def reset(self):
        if not messagebox.askyesno("Начать заново?", f"Сбросить прогресс и перемешать карточки в категории «{self.title}»? Остальные категории сохранятся.",parent=self.root):
            return
        self.section = "overview"
        self.store.data[self.level] = fresh(self.level)
        self.open_category(self.level)

    @property
    def title(self):
        return "Неправильные глаголы" if self.level==VERB_KEY else FILES[self.level]

    def load_part(self):
        self.state.update(started=True, current_part=self.part+1)
        self.section = "verbs" if self.level in SOUNDS else "words"
        ids = self.parts[self.part]
        self.record = self.state["sessions"].setdefault(str(self.part+1),
            dict(pending=[k for k in ids if k not in self.state["known"]],back=False,review=False))
        self.pending = [CARDS[self.level][k] for k in self.record["pending"]]
        self.back = self.record["back"]
        self.previous = "review" if self.record["review"] else ("study" if self.pending else "ready")
        self.mode = self.previous
        self.root.focus_set()
        q = self.record.get("quiz")
        if q:
            self.mode, self.general, self.good = q["mode"], q["general"], q["good"]
            self.index, self.errors = q["index"], q["errors"]
            self.questions = [CARDS[self.level][k] for k in q["questions"]]
            for field, value in zip(self.inputs,q["inputs"]):
                field.delete(0,"end")
                field.insert(0,value)
        self.notice = ""
        self.draw()
        if self.mode == "question":
            self.inputs[int(bool(self.inputs[0].get()))].focus_set()

    def resume(self):
        self.root.focus_set()
        self.notice = ""
        self.mode = self.previous
        self.draw()

    def repeat(self):
        self.pending = [CARDS[self.level][k] for k in self.parts[self.part]]
        self.study()

    def study(self):
        self.root.focus_set()
        self.mode = "study" if self.pending else "ready"
        self.back = False
        self.notice = ""
        self.draw()

    def flip(self, event=None):
        if self.section in ("words","verbs") and self.mode == "study":
            self.back = not self.back
            self.draw()
            return "break"

    def know(self):
        name = self.pending.pop(0)[0]
        if name not in self.state["known"]:
            self.state["known"].append(name)
        self.study()

    def review(self):
        if len(self.pending) == 1:
            self.mode = "review"
            self.back = True
            self.draw()
        else:
            self.pending.insert(2, self.pending.pop(0))
            self.study()

    def next_part(self):
        if self.mode != "passed" and not (self.section=="words" and self.mode=="ready"):
            return
        if self.part+1 == len(self.parts):
            self.overview()
            return
        self.write()
        self.part += 1
        self.load_part()

    def start(self, general=False):
        if self.mode != "summary":
            self.previous = self.mode
        self.general = general
        pool = list(CARDS[self.level].values()) if general else [CARDS[self.level][k] for k in self.parts[self.part]]
        self.questions = random.sample(pool, min(30,len(pool)) if general else len(pool))
        self.index = self.errors = 0
        self.ask()

    def ask(self):
        self.mode = "question"
        self.notice = ""
        for entry in self.inputs:
            entry.delete(0, "end")
        self.draw()
        self.inputs[0].focus_set()

    def check(self):
        ans = [field.get().strip() for field in self.inputs]
        if not all(ans):
            self.notice = "Заполните оба поля"
            self.draw()
            self.inputs[ans.index("")].focus_set()
            return
        verb = self.questions[self.index]
        self.good = correct(verb, *ans)
        self.errors += int(not self.good)
        self.mode = "failed" if not self.general and self.errors > 3 else "feedback"
        if self.mode == "failed" or self.index+1 == len(self.questions):
            self.state["results"].append(dict(general=self.general, part=self.part+1,
                correct=self.index+1-self.errors, total=len(self.questions), errors=self.errors,
                answered=self.index+1, failed=self.mode=="failed"))
            if not self.general and self.mode!="failed":
                for field in ("known","passed"):
                    self.state[field] = list(dict.fromkeys(self.state[field]+[q[0] for q in self.questions]))
                self.pending = [c for c in self.pending if c not in self.questions]
                self.previous = "study" if self.pending else "ready"
        self.root.focus_set()
        self.draw()

    def proceed(self):
        self.index += 1
        if self.index < len(self.questions):
            self.ask()
        else:
            self.mode = "summary" if self.general else "passed"
            self.draw()

    def enter(self, event):
        if self.section in ("settings","picker"):
            self.apply_size()
        elif self.section=="overview":
            self.load_part()
        elif self.section in ("words","verbs"):
            if self.mode=="question" and event.widget is self.inputs[0] and not self.inputs[1].get().strip():
                self.inputs[1].focus_set()
            elif self.section=="words" and self.mode=="ready":
                pass
            else:
                action = {"study":self.know, "review":self.study, "ready":self.start,
                          "question":self.check, "feedback":self.proceed,"failed":self.repeat}.get(self.mode)
                if action:
                    action()
        return "break"

    def tab(self, event):
        if self.section in ("words","verbs"):
            if self.mode=="study":
                self.review()
            elif self.mode=="question":
                self.inputs[int(event.widget is self.inputs[0])].focus_set()
        return "break"

    def escape(self, event):
        if self.section in ("picker","settings"):
            self.leave_setup()
        elif self.section in ("verbs","words"):
            self.overview()
        elif self.section=="overview" and self.level!=VERB_KEY:
            self.levels()
        else:
            self.home()

    def target(self, event):
        for left, top, right, bottom, action in reversed(self.hits):
            if left <= event.x <= right and top <= event.y <= bottom:
                return action

    def motion(self, event):
        self.canvas.config(cursor="hand2" if self.target(event) else "")

    def click(self, event):
        action = self.target(event)
        if action:
            action()

    # Центр окна служит началом координат для всей карточки.
    def xy(self, x, y):
        return round(self.cx + x*self.s), round(self.cy + y*self.s)

    def rect(self, x, y, w, h, fill, radius=12, border=None, action=None):
        a, b = self.xy(x, y)
        c, d = self.xy(x+w, y+h)
        r = min(radius*self.s, (d-b)/2, (c-a)/2)
        self.canvas.create_polygon(a+r,b,c-r,b,c,b,c,b+r,c,d-r,c,d,c-r,d,
                                   a+r,d,a,d,a,d-r,a,b+r,a,b, smooth=True,
                                   splinesteps=20, fill=fill, outline=border or fill)
        if action:
            self.hits.append((a,b,c,d,action))

    def text(self, x, y, value, size=16, color=TEXT, bold=False, anchor="center", limit=0):
        font = ("Arial", -round(size*self.s), "bold" if bold else "normal")
        item = self.canvas.create_text(*self.xy(x,y), text=value, fill=color, font=font,
                                       anchor=anchor, justify="left" if anchor=="w" else "center")
        if limit:
            a, _, c, _ = self.canvas.bbox(item)
            if c-a > limit*self.s:
                fitted = max(11, int(size*self.s*limit*self.s/(c-a)))
                self.canvas.itemconfigure(item, font=("Arial",-fitted,font[2]))

    def button(self, x, y, w, title, action, fill=PANEL, hotkey="", h=48):
        fg = TEXT if fill == PANEL else DARK
        self.rect(x,y,w,h,fill,12,LINE if fill==PANEL else fill,action)
        offset = 0
        if hotkey:
            k = 60 if hotkey == "Enter" else 46
            self.rect(x+w-k-13,y+(h-26)/2,k,26,fill,6,fg)
            self.text(x+w-13-k/2,y+h/2,hotkey,13,fg,True)
            offset = k+14
        self.text(x+(w-offset)/2,y+h/2,title,16 if h<48 else 18,fg,True,limit=w-offset-18)

    def field(self, i, x, y, w):
        field = self.inputs[i]
        field.config(font=("Arial",-round(21*self.s)))
        a,b = self.xy(x,y)
        field.place(x=a,y=b,width=round(w*self.s),height=round(52*self.s))

    def draw_home(self):
        self.text(0,-231,"Английский",42,TEXT,True)
        self.text(0,-175,"Что будем изучать?",21,MUTED)
        for x,key,title,sub,sample,colour,section in (
            (-400,"1","Неправильные глаголы",f"Глаголов: {len(VERBS)}  ·  Карточки и тесты","  ·  ".join(VERBS[0][:3]) if VERBS else "Открыть список",ACCENT,"verbs"),
            (10,"2","Все колоды",f"Файлов в cards: {len(FILES)}","Слова и свои наборы",MINT,"levels")):
            self.rect(x,-105,390,262,PANEL,22,LINE,lambda name=section:self.select(name))
            self.rect(x+24,-80,36,34,BG,8,LINE)
            self.text(x+42,-63,key,16,colour,True)
            self.text(x+26,-6,title,26,TEXT,True,"w",338)
            self.text(x+26,34,sub,17,MUTED,False,"w")
            self.text(x+26,106,sample,20,colour,True,"w",300)
            self.text(x+346,106,"→",25,colour,True)
        self.text(0,223,"Выберите раздел мышью или нажмите 1 или 2",16,MUTED)

    def page_items(self):
        offset = self.page*PAGE_SIZE
        return list(FILES)[offset:offset+PAGE_SIZE]

    def move_page(self, delta):
        if self.section != "levels":
            return
        self.page = max(0,min(self.page+delta,(len(FILES)-1)//PAGE_SIZE))
        self.draw()

    def refresh(self):
        if self.section!="levels" or not self.write():
            return
        previous = {k:globals()[k] for k in
                    ("CARDS","SOUNDS","PHRASES","FILES","ISSUES","VERBS","WORDS","IPA","EXAMPLES","DIRECTORY")}
        try:
            load_cards(DIRECTORY, tolerant=True)
            self.store = Progress(self.store.path, tolerant=True)
        except (OSError,ValueError,TypeError,KeyError,IndexError,AttributeError) as error:
            globals().update(previous)
            messagebox.showerror("Не удалось обновить список",str(error),parent=self.root)
            return
        self.move_page(0)

    def open_directory(self):
        try:
            os.startfile(str(DIRECTORY))
        except OSError as error:
            messagebox.showerror("Папка cards",str(error),parent=self.root)

    def draw_levels(self):
        if sys.platform == "win32":
            self.button(-6,-327,198,"Открыть папку",self.open_directory,h=41)
        self.text(-400,-236,"Все колоды",32,TEXT,True,"w")
        self.button(205,-327,195,"Обновить  ·  F5",self.refresh,h=41)
        self.text(400,-236,f"Файлов: {len(FILES)}",17,MUTED,False,"e")
        if not FILES:
            self.text(0,-20,"Добавьте файлы в папку cards",26,TEXT,True)
            self.text(0,32,"Затем нажмите F5",18,ACCENT)
        for i,key in enumerate(self.page_items()):
            y = -191+i*86
            error = ISSUES.get(key)
            self.rect(-400,y,800,76,PANEL,14,LINE,lambda k=key:self.choose_level(k))
            self.rect(-382,y+18,40,40,BG,8,LINE)
            self.text(-362,y+38,str(i+1),17,ACCENT,True)
            name = FILES[key]
            short = name if len(name)<=44 else name[:30]+"…"+name[-12:]
            self.text(-321,y+24,short,19,TEXT,True,"w",470)
            if error:
                self.text(-321,y+52,error[:70],14,CORAL,False,"w",547)
                self.text(360,y+38,"Ошибка",16,CORAL,True,"e")
            else:
                total = len(CARDS[key])
                done = len(self.store.data[key]["known"])
                label = "Глаголы" if key in SOUNDS else "Слова"
                self.text(-321,y+52,label,14,MUTED,False,"w")
                self.rect(-219,y+49,335,6,LINE,3)
                if done:
                    self.rect(-219,y+49,335*done/total,6,ACCENT,3)
                self.text(313,y+38,f"Знаю {done} из {total}",16,MINT if total==done else TEXT,True,"e")
                self.text(360,y+38,"→",23,ACCENT,True)
        pages = max(1,(len(FILES)+PAGE_SIZE-1)//PAGE_SIZE)
        if self.page:
            self.button(-400,251,148,"‹  Назад",lambda:self.move_page(-1),h=40)
        if self.page+1<pages:
            self.button(252,251,148,"Далее  ›",lambda:self.move_page(1),h=40)
        self.text(0,271,f"Страница {self.page+1} из {pages}",16,MUTED)
        self.text(0,321,"Выберите файл мышью или цифрой   ·   JSON, TXT, CSV, TSV",15,MUTED)

    def draw_overview(self):
        self.text(0,-242,self.title,32,TEXT,True,limit=750)
        total = len(self.state["order"])
        count = len(self.state["known"])
        self.rect(-350,-185,700,194,PANEL,20,LINE)
        self.text(-315,-139,f"Часть {self.part+1} из {len(self.parts)}",22,TEXT,True,"w")
        self.text(315,-139,f"Знаю {count} из {total}",18,ACCENT,True,"e")
        self.rect(-315,-100,630,9,LINE,5)
        if count:
            self.rect(-315,-100,630*count/total,9,ACCENT,5)
        record = self.state["sessions"].get(str(self.part+1),{})
        q = record.get("quiz")
        if q:
            result = q["mode"] in ("passed","summary")
            info = ("Общий тест" if q["general"] else "Тест по части")
            info += f"   ·   Верно {q['index']-q['errors']} из {q['index']}" if result else (
                f"   ·   Вопрос {q['index']+1} из {len(q['questions'])}   ·   Ошибок: {q['errors']}")
        else:
            left = len(record.get("pending", self.parts[self.part]))
            info = f"Осталось карточек в части: {left}" if left else "Все карточки этой части пройдены"
        self.text(0,-43,info,17,MUTED)
        self.button(-350,39,700,"Продолжить обучение",self.load_part,ACCENT,"Enter",58)
        self.button(-350,114,341,"Выбрать часть",lambda:self.open_settings(True))
        self.button(9,114,341,f"Слов в части: {self.size}",self.open_settings)
        self.button(-165,209,330,"Начать заново",self.reset)
        if self.state["results"]:
            last = self.state["results"][-1]
            title = "Общий тест" if last["general"] else "Тест по части"
            score = f"Верно {last['correct']} из {last['answered']}"
            if last["failed"]:
                score += "   ·   Нужно повторить"
            self.text(0,292,f"{title}   ·   {score}",16,MUTED)

    def draw_setup(self):
        picker = self.section=="picker"
        self.text(0,-236,self.title,30,TEXT,True,limit=750)
        self.rect(-400,-190,800,380,PANEL,22,LINE)
        self.text(0,-119,"Номер части" if picker else "Сколько слов в одной части?",28,TEXT,True)
        limit = len(self.parts) if picker else len(self.state["order"])
        self.text(0,-65,f"Введите число от 1 до {limit}",18,MUTED)
        self.field(0,-94,-24,188)
        hint = "У каждой части своя очередь повторения." if picker else "Порядок карточек и изученные слова сохранятся."
        self.text(0,78,self.notice or hint,17,CORAL if self.notice else MUTED)
        self.button(-400,217,392,"Назад",self.leave_setup,h=60)
        self.button(8,217,392,"Продолжить",self.apply_size,ACCENT,"Enter",60)

    def leave_setup(self):
        if self.state["started"]:
            self.overview()
        elif self.level == VERB_KEY:
            self.home()
        else:
            self.levels()

    def draw_words(self):
        total = len(self.parts[self.part])
        done = total-len(self.pending)
        self.text(-400,-249,f"{self.title}    ·    Часть {self.part+1} из {len(self.parts)}",19,TEXT,True,"w",550)
        self.text(400,-249,f"Знаю {done} из {total}",17,TEXT,True,"e")
        self.rect(-400,-224,800,9,LINE,5)
        if done:
            self.rect(-400,-224,800*done/total,9,ACCENT,5)
        self.rect(-400,-190,800,380,PANEL,22,"#50505C",self.flip if self.mode=="study" else None)
        if not self.pending:
            last = self.part+1 == len(self.parts)
            self.text(0,-45,"Часть пройдена",32,MINT,True)
            self.text(0,27,f"Изучено на уровне: {len(self.state['known'])} из {len(self.state['order'])}",22,TEXT,True)
            self.button(-400,217,392,"Повторить часть",self.repeat,h=60)
            self.button(8,217,392,"К разделу" if last else "Следующая часть",self.next_part,ACCENT,h=60)
            return
        word,ipa,translation = self.pending[0]
        if self.mode=="review":
            self.text(0,-58,word,44,TEXT,True,limit=725)
            self.text(0,0,ipa,26,ACCENT,limit=725)
            self.text(0,69,translation,33,TEXT,True,limit=725)
            self.button(-200,217,400,"Повторить карточку",self.study,ACCENT,"Enter",60)
            return
        if self.back:
            self.text(0,-12,translation,52,TEXT,True,limit=725)
        else:
            self.text(0,-41 if ipa else -12,word,56,TEXT,True,limit=725)
            self.text(0,35,ipa,29,ACCENT,limit=725)
        self.text(0,151,"↻   Показать слово" if self.back else "↻   Показать перевод",16,MUTED,True)
        self.draw_actions()

    def draw(self, event=None):
        if event is None:
            self.write()
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        if width < 10 or height < 10:
            return
        self.cx, self.cy = width/2, height/2
        self.s = min(width/860, height/720, 1.18)
        self.canvas.delete("all")
        self.hits.clear()
        active = 2 if self.section=="verbs" and self.mode=="question" else int(self.section in ("settings","picker"))
        for field in self.inputs[active:]:
            field.place_forget()
        if self.save_error:
            self.text(0,347,"Не удалось сохранить прогресс. Проверьте доступ к файлу.",14,CORAL)
        if self.section == "home":
            self.draw_home()
            return
        self.button(-400,-327,112,"‹  Меню",self.home,h=41)
        if self.section == "levels":
            self.draw_levels()
            return
        if self.section=="overview":
            if self.level!=VERB_KEY:
                self.button(238,-327,162,"Все колоды",self.levels,h=41)
            self.draw_overview()
            return
        if self.section in ("settings","picker"):
            self.draw_setup()
            return
        if self.section == "words":
            self.button(216,-327,184,"К разделу  ·  Esc",self.overview,h=41)
            self.draw_words()
            return
        self.button(-278,-327,149,"К разделу",self.overview,h=41)
        learning = self.mode in ("study","review","ready")
        if learning:
            self.button(-119,-327,155,"Тест по части",self.start,h=41)
            self.button(46,-327,177,f"Общий тест · {min(30,len(CARDS[self.level]))}",lambda:self.start(True),h=41)
            self.button(233,-327,167,f"Слов в части: {self.size}",self.open_settings,h=41)
        elif self.mode != "settings":
            self.text(400,-307,"Общий тест" if self.general else "Тест по части",18,ACCENT,True,"e")
        if self.mode != "settings":
            if learning:
                total = len(self.parts[self.part])
                count = total-len(self.pending)
                left, right = f"Часть {self.part+1} из {len(self.parts)}", f"Знаю {count} из {total}"
            else:
                total = len(self.questions)
                count = min(total,self.index+int(self.mode!="question"))
                left = f"Вопрос {min(self.index+1,total)} из {total}"
                right = f"Ошибок: {self.errors}"
            self.text(-400,-249,left,17,TEXT,True,"w")
            self.text(400,-249,right,17,TEXT,True,"e")
            self.rect(-400,-224,800,9,LINE,5)
            if count:
                self.rect(-400,-224,800*count/total,9,ACCENT,5)
        self.rect(-400,-190,800,380,PANEL,22,"#50505C",self.flip if self.mode=="study" else None)
        if self.mode in ("study","review"):
            self.draw_card()
        else:
            self.draw_panel()
        self.draw_actions()

    def draw_card(self):
        verb = self.pending[0]
        captions = [("Infinitive","Начальная форма"), ("Past Simple","Прошедшее время"),
                    ("Past Participle","Причастие прошедшего времени")]
        for i,(en,ru) in enumerate(captions):
            y = -130+i*106
            self.text(-370,y-11,en,17,TEXT,True,"w")
            self.text(-370,y+13,ru,14,MUTED,False,"w",199)
            self.text(-153,y-13,verb[i],35,TEXT,True,"w",204)
            self.text(-153,y+23,SOUNDS[self.level][verb[0]][i],21,ACCENT,False,"w",204)
            if self.back:
                gloss,phrase,meaning = PHRASES[self.level][verb[0]][i]
                self.text(74,y-24,gloss,20,ACCENT,True,"w",303)
                self.text(74,y+2,phrase,16,TEXT,False,"w",303)
                self.text(74,y+25,meaning,15,MUTED,False,"w",303)
            self.canvas.create_line(*self.xy(-370,y+53),*self.xy(370,y+53),fill=LINE)
        hint = "Повторите последнее слово" if self.mode=="review" else (
            "Показать формы" if self.back else "Показать перевод")
        self.text(0,162,"↻   "+hint,16,TEXT,True)

    def draw_panel(self):
        if self.mode in ("question","feedback","failed"):
            verb = self.questions[self.index]
            self.text(0,-133,verb[0],39,TEXT,True,limit=730)
            self.text(0,-89,verb[3],20,ACCENT,limit=730)
            if self.mode=="question":
                for i,label in enumerate(("Past Simple","Past Participle")):
                    x = -302+318*i
                    self.text(x,-24,label,17,TEXT,True,"w")
                    self.field(i,x,0,286)
                help_text = "Для be напишите was/were в первом поле." if verb[0]=="be" else (
                    "Ответьте на все вопросы." if self.general else "При четвёртой ошибке часть нужно повторить.")
                self.text(0,119,self.notice or help_text,17,CORAL if self.notice else MUTED)
            else:
                result = "Верно!" if self.good else ("Четвёртая ошибка" if self.mode=="failed" else "Ошибка")
                self.text(0,-10,result,24,MINT if self.good else CORAL,True)
                self.text(0,48,"  ·  ".join(verb[:3]),26,TEXT,True)
                if self.mode=="failed":
                    self.text(0,119,"Повторите эту часть и попробуйте снова.",17,MUTED)
        elif self.mode=="ready":
            self.text(0,-48,"Все слова части изучены",31,MINT,True)
            self.text(0,20,"В тесте укажите Past Simple и Past Participle.",19)
            self.text(0,69,"Допускается до трёх ошибок.",17,MUTED)
        else:
            self.text(0,-87,"Результат" if self.general else "Тест пройден",27,MINT,True)
            self.text(0,-5,f"{len(self.questions)-self.errors} из {len(self.questions)}",48,TEXT,True)
            self.text(0,77,"Можно вернуться к карточкам." if self.general else
                      "Выберите, что делать дальше.",18,MUTED)

    def draw_actions(self):
        last = self.part+1==len(self.parts)
        actions = {
            "study": ("Не знаю",self.review,"Знаю",self.know),
            "review": ("Повторить часть",self.repeat,"Повторить карточку",self.study),
            "ready": ("Повторить часть",self.repeat,"Пройти тест",self.start),
            "question": ("Вернуться к карточкам",self.resume,"Проверить",self.check),
            "feedback": ("Вернуться к карточкам",self.resume,
                         "Результат" if self.index+1==len(self.questions) else "Следующий вопрос",self.proceed),
            "passed": ("Повторить часть",self.repeat,"К разделу" if last else "Следующая часть",self.next_part),
            "summary": ("Вернуться к карточкам",self.resume,"Повторить тест",lambda:self.start(True))}
        if self.mode=="failed":
            self.button(-200,217,400,"Повторить часть",self.repeat,ACCENT,"Enter",60)
            return
        text1,fn1,text2,fn2 = actions[self.mode]
        study = self.mode=="study"
        self.button(-400,217,392,text1,fn1,CORAL if study else PANEL,"Tab" if study else "",60)
        self.button(8,217,392,text2,fn2,MINT if study else ACCENT,
                    "" if self.mode in ("passed","summary") else "Enter",60)
        if study:
            self.rect(-132,302,84,28,BG,6,MUTED)
            self.text(-90,316,"Пробел",14,TEXT,True)
            self.text(-34,316,"Перевернуть карточку",15,MUTED,False,"w")
            self.button(224,297,176,"Повторить часть",self.repeat,h=38)
        elif self.mode=="question":
            self.text(0,315,"Tab   ·   Переключить поле",16,MUTED)


def main():
    if "--check" in sys.argv or "--smoke" in sys.argv:
        load_cards(BASE/"cards", tolerant="--smoke" in sys.argv)
        return
    root = tk.Tk()
    try:
        (BASE/"cards").mkdir(exist_ok=True)
        load_cards(BASE/"cards",tolerant=True)
    except (OSError,ValueError) as error:
        root.withdraw()
        messagebox.showerror("Не удалось загрузить карточки",f"{error}\n\nПроверьте папку {BASE / 'cards'}",parent=root)
        root.destroy()
        return
    try:
        store = Progress(SAVE_FILE,tolerant=True)
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError) as error:
        root.withdraw()
        messagebox.showerror("Не удалось открыть progress.json",
            f"{SAVE_FILE}\n{error}\n\nПроверьте доступ к папке и формат файла. "
            "Если вы меняли карточки, проверьте прежние названия слов. Сохранение не перезаписано.",parent=root)
        root.destroy()
        return
    Trainer(root, store)
    root.mainloop()


if __name__ == "__main__":
    main()
