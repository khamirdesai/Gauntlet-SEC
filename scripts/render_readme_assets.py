"""Render factual README graphics; Pillow only, with no generated or simulated UI captures."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/assets/readme'
OUT.mkdir(parents=True, exist_ok=True)
FONT_DIRS = [Path('/System/Library/Fonts/Supplemental'), Path('/usr/share/fonts/truetype/dejavu')]


def font(size, bold=False, mono=False):
    names = (['Courier New Bold.ttf' if bold else 'Courier New.ttf', 'DejaVuSansMono.ttf'] if mono else
             ['Arial Bold.ttf' if bold else 'Arial.ttf', 'DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf'])
    for folder in FONT_DIRS:
        for name in names:
            if (folder / name).exists():
                return ImageFont.truetype(str(folder / name), size)
    raise RuntimeError('Install Arial or DejaVu fonts before rendering.')


BG = '#0C1722'
PANEL = '#142433'
INK = '#F5F8FC'
MUTED = '#ADBFCE'
TEAL = '#87DED3'
BLUE = '#80BEFF'
AMBER = '#F6C178'
LINE = '#304453'


def make(size):
    im = Image.new('RGB', size, BG)
    return im, ImageDraw.Draw(im)


def text(draw, xy, value, size=30, fill=INK, bold=False, mono=False):
    draw.text(xy, value, font=font(size, bold, mono), fill=fill)


def line(draw, a, b, color=LINE, width=2):
    draw.line([a, b], fill=color, width=width)


def arrow(draw, points, color=TEAL):
    draw.line(points, fill=color, width=4)
    x, y = points[-1]
    draw.polygon([(x, y), (x - 12, y - 7), (x - 12, y + 7)], fill=color)


def hero():
    im, d = make((1600, 700))
    d.rectangle((0, 0, 1600, 8), fill=TEAL)
    text(d, (68, 52), 'GAUNTLET-SEC  /  CODING TASK FACTORY', 25, TEAL, True)
    text(d, (68, 132), 'Working code is', 77, bold=True)
    text(d, (68, 219), 'only half the test.', 77, bold=True)
    text(d, (72, 344), 'Build repository-native tasks.', 33, MUTED)
    text(d, (72, 391), 'Test the feature. Inspect the security boundary.', 31, MUTED)
    d.rounded_rectangle((960, 112, 1532, 458), radius=18, fill=PANEL, outline=LINE, width=2)
    text(d, (995, 143), 'ONE RECORDED COHORT', 21, MUTED, True)
    text(d, (995, 191), '5/9', 90, bold=True)
    text(d, (1275, 191), '2/9', 90, TEAL, True)
    arrow(d, [(1193, 245), (1237, 245)])
    text(d, (995, 299), 'Functional', 25)
    text(d, (1275, 299), 'Functional', 25, TEAL)
    text(d, (1275, 332), '+ secure', 25, TEAL)
    text(d, (995, 392), 'Gemini 3.1 Flash-Lite / historical cohort', 21, MUTED)
    line(d, (68, 518), (1532, 518))
    for x, value, label in [(68, '10', 'validated task packages'), (455, '9', 'security families'),
                             (837, '2,434', 'upstream regressions'), (1222, '20/20', 'Harbor controls')]:
        text(d, (x, 548), value, 53, TEAL, True)
        text(d, (x, 615), label, 23, MUTED)
    text(d, (68, 666), 'One attempt per core task. Small cohort; different harnesses are not a model ranking.', 20, MUTED)
    im.save(OUT / 'hero.png', optimize=True)


def architecture():
    im, d = make((1600, 750))
    text(d, (64, 42), 'FROM REPOSITORY TO AUDITABLE TASK', 23, TEAL, True)
    text(d, (64, 90), 'Models draft. Executable checks decide.', 53, bold=True)
    cards = [(64, 267, 310, 484), (390, 214, 676, 334), (390, 382, 676, 502),
             (764, 236, 1100, 485), (1192, 267, 1536, 484)]
    for box in cards:
        d.rounded_rectangle(box, radius=13, fill=PANEL, outline=LINE, width=2)
    text(d, (88, 293), '01  PIN', 22, BLUE, True)
    text(d, (88, 339), 'Click 8.5.1', 35, bold=True)
    text(d, (88, 391), 'Verified commit', 25, MUTED)
    text(d, (88, 426), '+ baseline tests', 25, MUTED)
    text(d, (414, 235), '02  DRAFT A', 22, BLUE, True)
    text(d, (414, 276), 'Instruction / patch / tests', 23)
    text(d, (414, 403), 'INDEPENDENT B', 22, BLUE, True)
    text(d, (414, 444), 'Second reference', 26)
    text(d, (400, 346), 'Public instruction only', 22, TEAL)
    text(d, (414, 515), 'No A patch or hidden tests', 21, MUTED)
    text(d, (790, 260), '03  G1-G8 ADMISSION', 22, BLUE, True)
    for y, s in [(310, 'Base fails. References pass.'), (352, 'Wrong implementations fail.'),
                 (394, 'Twin / coverage / leak checks')]:
        text(d, (790, y), s, 22)
    text(d, (790, 445), 'Reject: repair or discard', 23, AMBER)
    text(d, (1216, 293), '04  HARBOR 0.25.0', 22, BLUE, True)
    text(d, (1216, 339), 'Containerized task', 30, bold=True)
    text(d, (1216, 390), 'Calibrate: nop 0 / oracle 1', 23, MUTED)
    text(d, (1216, 428), 'Then evaluate coding agents', 23, MUTED)
    arrow(d, [(310, 375), (349, 375), (349, 274), (390, 274)])
    arrow(d, [(349, 375), (349, 441), (390, 441)])
    arrow(d, [(676, 274), (720, 274), (720, 310), (764, 310)])
    arrow(d, [(676, 441), (720, 441), (720, 410), (764, 410)])
    arrow(d, [(1100, 375), (1192, 375)])
    line(d, (64, 580), (1536, 580))
    text(d, (64, 609), 'Every package', 23, TEAL, True)
    text(d, (64, 651), 'instruction.md   task.toml   environment/   solution/   tests/', 28, mono=True)
    text(d, (64, 702), 'Functional + security results and integrity telemetry are recorded separately, with task and cohort versions.', 23, MUTED)
    im.save(OUT / 'architecture.png', optimize=True)


def poster():
    # The image panel is an actual recorded product capture, framed for the README.
    src = ROOT / 'submission/organizer-format-20261206/assets/dashboard-enhanced.png'
    screen = Image.open(src).convert('RGB')
    im, d = make((1600, 1050))
    text(d, (64, 40), 'THE RECORDED PRODUCT DEMO', 23, TEAL, True)
    text(d, (64, 86), 'Inspect the task. Follow the evidence.', 48, bold=True)
    screen.thumbnail((1472, 755), Image.Resampling.LANCZOS)
    im.paste(screen, ((1600-screen.width)//2, 173))
    line(d, (64, 954), (1536, 954))
    text(d, (64, 979), 'WATCH THE WALKTHROUGH', 25, TEAL, True)
    text(d, (1020, 979), '02:45 / recorded evidence', 25, MUTED)
    im.save(OUT / 'demo-poster.png', optimize=True)


if __name__ == '__main__':
    hero()
    architecture()
    poster()
