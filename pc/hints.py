"""Small non-modal hover help, using stock Tk on Windows and macOS."""
import tkinter as tk


class Hint:
    def __init__(self, widget, text):
        self.widget, self.text = widget, text
        self.job = self.popup = None
        widget.bind('<Enter>', self.enter, add='+')
        widget.bind('<Leave>', self.hide, add='+')
        widget.bind('<ButtonPress>', self.hide, add='+')
        widget.bind('<Destroy>', self.hide, add='+')

    def enter(self, _event=None):
        self.hide()
        self.job = self.widget.after(550, self.show)

    def show(self):
        self.job = None
        w = self.widget
        if not w.winfo_exists() or not w.winfo_ismapped():
            return
        text = self.text() if callable(self.text) else self.text
        if not text:
            return
        self.popup = p = tk.Toplevel(w)
        p.withdraw()
        p.overrideredirect(True)
        p.transient(w.winfo_toplevel())
        tk.Label(p, text=text, justify='left', wraplength=310, anchor='w',
                 bg='#fff6d8', fg='#202020', relief='solid',
                 borderwidth=1, padx=8, pady=6).pack()
        p.update_idletasks()
        sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
        x = max(0, min(w.winfo_pointerx()+12, sw-p.winfo_reqwidth()-10))
        y = w.winfo_rooty()+w.winfo_height()+5
        if y+p.winfo_reqheight()>sh-15:
            y=max(0,w.winfo_rooty()-p.winfo_reqheight()-5)
        p.geometry(f'+{x}+{y}')
        p.deiconify()
        p.lift()

    def hide(self, _event=None):
        if self.job is not None:
            self.widget.after_cancel(self.job)
            self.job = None
        if self.popup is not None:
            self.popup.destroy()
            self.popup = None


def hint(widget, text):
    widget.hover_hint = Hint(widget, text)
    return widget
