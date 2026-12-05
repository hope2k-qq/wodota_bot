"""
Разбор одного вопроса: почему бот перестал покупать предметы.

Читает хвост `logs/bot.log` и настройки этого ПК и пишет словами, на чём
встал закуп: сработала ли защита «купилось не то», молчит ли магазин при
полном кошельке, или бот ждёт цену, которой не бывает.

    py why_items.py              последний матч
    py why_items.py 5            последние пять матчей
"""

import io
import os
import re
import sys

import core

TAIL = 4 * 1024 * 1024
HALT = re.compile(r"ОСТАНАВЛИВАЮ покупки: вместо (.+?) купилось")
RETRY = re.compile(r"покупки были остановлены")
STATE = re.compile(r"состояние: .*предметов (\d+) из (\d+), "
                   r"золота (\d+) из (\d+)")
BOUGHT = re.compile(r"куплено (\d+)/(\d+): (.+)$")
FAILED = re.compile(r"не куплено: (.+?) —")
WRONG = re.compile(r"вместо (.+?) купилось: (.+)$")
END = re.compile(r"ИТОГ МАТЧА")


def tail_lines():
    path = core.file("bot.log")
    if not os.path.exists(path):
        return []
    size = os.path.getsize(path)
    with io.open(path, encoding="utf-8", errors="replace") as f:
        if size > TAIL:
            f.seek(size - TAIL)
            f.readline()
        return f.read().split("\n")


def matches(lines, want):
    out, cur = [], []
    for line in lines:
        cur.append(line)
        if END.search(line):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out[-want:] if want < len(out) else out


def prices_check():
    bad = []
    learned = core.prices()
    for name, row in sorted(learned.items()):
        book = core.item_info(name).get("cost") or 0
        got = row.get("cost") or 0
        if book and got > book * 1.15:
            bad.append((core.item_title(name), got, book, row.get("at", "")))
    return bad


def tell(block, n):
    halts = [HALT.search(x) for x in block]
    halts = [m.group(1) for m in halts if m]
    wrongs = [WRONG.search(x) for x in block]
    wrongs = [(m.group(1), m.group(2)) for m in wrongs if m]
    fails = [FAILED.search(x) for x in block]
    fails = [m.group(1) for m in fails if m]
    states = [STATE.search(x) for x in block]
    states = [tuple(int(g) for g in m.groups()) for m in states if m]
    last_buy = [BOUGHT.search(x) for x in block]
    last_buy = [m.groups() for m in last_buy if m]
    retries = len([x for x in block if RETRY.search(x)])

    print("=" * 62)
    print("матч %d: строк в логе %d" % (n, len(block)))
    if last_buy:
        got, all_, name = last_buy[-1]
        print("куплено предметов: %s из %s, последний — %s"
              % (got, all_, name.strip()))
    else:
        print("покупок в этом матче не было вовсе")

    if states:
        bought, total, gold, need = states[-1]
        print("последняя сводка: предметов %d из %d, золота %d, ждём %d"
              % (bought, total, gold, need))
    else:
        bought = total = gold = need = 0

    if halts:
        print()
        print("ПРИЧИНА: сработала защита «купилось не то» на предмете %s."
              % halts[-1])
        if wrongs:
            print("         вместо %s в сумке появилось: %s"
                  % (wrongs[-1][0], wrongs[-1][1]))
        print("         чаще всего это грязное поле поиска в магазине:")
        print("         проверь точку shop_search_field в профиле экрана.")
        print("         повторов после остановки за матч: %d" % retries)
    elif states and bought < total and gold >= need > 0:
        print()
        print("ПРИЧИНА: золота хватает (%d при цене %d), но предмет так и не"
              % (gold, need))
        print("         появился в сумке — магазин не отрабатывает.")
        if fails:
            print("         последний несработавший: %s" % fails[-1])
        print("         проверь точки shop_toggle, shop_search_field,")
        print("         shop_first_result в профиле экрана.")
    elif states and bought < total:
        print()
        print("ПРИЧИНА: бот просто копит на %d, а золота %d." % (need, gold))
        print("         Если сумма выглядит завышенной — смотри замеры ниже.")
    elif not states and not last_buy:
        print()
        print("Судить не по чему: в этом куске лога закуп не начинался.")
    else:
        print()
        print("Закуп в этом матче отработал полностью.")


def main():
    want = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 1
    lines = tail_lines()
    if not lines:
        print("лога нет: %s" % core.file("bot.log"))
        return
    blocks = matches(lines, want)
    for i, block in enumerate(blocks, 1):
        tell(block, i)

    bad = prices_check()
    print("=" * 62)
    if bad:
        print("Замеренные цены выше расчётных — бот будет ждать лишнего:")
        for title, got, book, at in bad:
            print("  %-26s замер %6d, по файлам игры %6d   (%s)"
                  % (title, got, book, at))
        print("Поправить: data/prices.json, строку предмета просто удалить.")
    else:
        print("Замеренные цены сходятся с файлами игры, тут всё чисто.")


if __name__ == "__main__":
    main()
