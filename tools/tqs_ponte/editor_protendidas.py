r"""VI.11b2: abre o Editor de Lajes Protendidas do TQS (EAGLPRO) num pavimento e o comanda por script, em segundo plano.

A API Python do TQS não tem RPU nem cabo, mas o editor aceita comandos do próprio menu e pontos pela fila de entrada
(`TQSEag.Exec.Command` e `TQSEag.Entry`). O código entra no editor pela «Ponte Claude» que o Eng. Rodrigo instalou no
TQS (canal local 127.0.0.1 com token). As janelas de dados do editor são diálogos comuns do Windows: são preenchidas por
mensagens, sem mouse, teclado nem foco.

Só grava em edifícios de teste `C:\TQS\EST-…` (regra do projeto); recusa os outros. Só Windows (ctypes, sem
dependência nova). A ponte entra no modo «bloqueante»: no modo por timer o registro some sem atender (medido em
22/12/2026). O Python do editor precisa do pacote TQS no caminho (`--pacote-tqs`: pasta com `TQS\`).

Uso, com o edifício já montado e processado pela ponte (`montar_no_tqs.py --tudo`), que marca o pavimento protendido:

    python tools/tqs_ponte/editor_protendidas.py ida.json C:\TQS\EST-<nome> --pacote-tqs <pasta>

lança as RPUs do pacote que ainda não existem no pavimento, detalha todas, gera os cabos e calcula o hiperestático (que
salva o pavimento e refaz a grelha dele). O número de cabos fica com o pré-dimensionamento do TQS; as cordoalhas por cabo,
a bitola, a perda e os cobrimentos são os dos critérios do editor (padrão: 2 ø12,7, 15 % e 3,5 cm), e o roteiro avisa
quando o pacote pede outra coisa.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

EAGW = r"C:\TQSW\EXEC\X64\EAGW.EXE"
PONTE = r"C:\TQSW\EXEC\PYTHON\PonteClaude"
ID_LIGAR_BLOQUEANTE = "Ligar (modo &bloqueante)"
WM_CLOSE, WM_COMMAND, WM_SETTEXT, WM_GETTEXT = 0x10, 0x111, 0x0C, 0x0D
BM_CLICK, BM_GETCHECK, EN_CHANGE = 0xF5, 0xF0, 0x300


def edificio_permitido(pasta: str | Path) -> bool:
    """A pasta é de um pavimento de um edifício de teste: ...\\TQS\\EST-<nome>\\<pavimento>."""
    partes = [p.upper() for p in str(pasta).replace("\\", "/").split("/") if p]
    return any(a == "TQS" and b.startswith("EST-") for a, b in zip(partes, partes[1:])) and ".." not in partes


def pontos_do_eixo(pontos_m) -> list[tuple[float, float]]:
    """Pontos da RPU do Estructo (m) nas unidades do editor (cm)."""
    return [(round(x * 100.0, 3), round(y * 100.0, 3)) for x, y in pontos_m]


PADRAO_EDITOR = {"cabos": 0, "cordoalhas_por_cabo": 2, "bitola": 12.7, "perda_estimada": 15.0, "cp_superior": 3.5,
                 "cp_inferior": 3.5}
# janela «Dados de RPUs a inserir»: número do botão de cada opção (editor V25/V26, lido em 22/12/2026)
BOTOES_RPU = {("borda_esquerda", "1/2"): 1184, ("borda_esquerda", "Inteiro"): 1185,
              ("borda_direita", "1/2"): 1186, ("borda_direita", "Inteiro"): 1187,
              ("alinhamento", "Esquerda"): 1094, ("alinhamento", "Central"): 1095, ("alinhamento", "Direita"): 1096,
              ("ancoragem", "Ativa à esquerda"): 1188, ("ancoragem", "Ativa à direita"): 1189,
              ("ancoragem", "Duplamente ativa"): 1190, ("ancoragem", "Alternada"): 1191}
CAMPO_LARGURA = 1179


def fora_do_padrao(rpu: dict) -> list[str]:
    """Os dados da RPU do pacote que o editor não recebe na inserção e que diferem do padrão dele."""
    return [f"{rpu['nome']}: {k} {rpu[k]:g} (o editor usa {v:g})" for k, v in PADRAO_EDITOR.items()
            if abs(float(rpu.get(k, v)) - v) > 1e-6]


def vertical(rpu: dict) -> bool:
    """O eixo da RPU anda mais em y do que em x (modo «RPUs verticais» do editor)."""
    (x0, y0), (x1, y1) = rpu["pontos"][0], rpu["pontos"][-1]
    return abs(y1 - y0) > abs(x1 - x0)


def ja_lancada(rpu: dict, cantos: list, tol: float = 1.0) -> bool:
    """Alguma RPU gravada (4 cantos, cm) tem o centro e a direção desta? Vale para faixas de eixo reto e central."""
    (x0, y0), (x1, y1) = rpu["pontos"][0], rpu["pontos"][-1]
    for c in cantos:
        cx, cy = sum(p[0] for p in c) / len(c), sum(p[1] for p in c) / len(c)
        lx, ly = max(p[0] for p in c) - min(p[0] for p in c), max(p[1] for p in c) - min(p[1] for p in c)
        comp = ly if vertical(rpu) else lx
        if (abs(cx - (x0 + x1) / 2) < tol and abs(cy - (y0 + y1) / 2) < tol
                and abs(comp - max(abs(x1 - x0), abs(y1 - y0))) < tol):
            return True
    return False


# --- janelas (ctypes) -------------------------------------------------------------------------------------------------

def _user32():
    u = ctypes.windll.user32
    u.SendMessageTimeoutW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_uint,
                                      ctypes.c_uint, ctypes.c_void_p]
    u.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
    for f in ("GetMenu", "GetSubMenu", "GetParent", "GetWindow"):
        getattr(u, f).restype = ctypes.c_void_p
    u.GetMenu.argtypes = u.GetParent.argtypes = [ctypes.c_void_p]
    u.GetSubMenu.argtypes = u.GetMenuItemID.argtypes = [ctypes.c_void_p, ctypes.c_int]
    u.GetMenuItemCount.argtypes = [ctypes.c_void_p]
    u.GetMenuStringW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_int, ctypes.c_uint]
    return u


def enviar(h, msg, w=0, texto=None, espera=5000) -> int:
    r = ctypes.c_size_t()
    _user32().SendMessageTimeoutW(h, msg, w, texto, 2, espera, ctypes.byref(r))
    return r.value


def ler_texto(h, n=60000) -> str:
    b = ctypes.create_unicode_buffer(n)
    enviar(h, WM_GETTEXT, n, b)
    return b.value


def classe(h) -> str:
    b = ctypes.create_unicode_buffer(200)
    _user32().GetClassNameW(ctypes.c_void_p(h), b, 200)
    return b.value


def _enumerar(pai=None) -> list[int]:
    u, saida = _user32(), []
    tipo = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    f = tipo(lambda h, _l: saida.append(h) or True)
    if pai is None:
        u.EnumWindows(f, None)
    else:
        u.EnumChildWindows(ctypes.c_void_p(pai), f, None)
    return saida


def janelas(pid: int) -> list[int]:
    u, saida = _user32(), []
    for h in _enumerar():
        p = ctypes.c_ulong()
        u.GetWindowThreadProcessId(ctypes.c_void_p(h), ctypes.byref(p))
        if p.value == pid and u.IsWindowVisible(ctypes.c_void_p(h)):
            saida.append(h)
    return saida


class Dialogo:
    """Diálogo aberto do editor; controles pelo texto (sem «&») ou pelo número."""

    def __init__(self, h: int):
        self.h = h
        self.titulo = ler_texto(h)

    def controles(self) -> list[tuple[int, int, str, str, int]]:
        """(janela, número, classe, texto, marcado) de cada controle, na ordem do diálogo."""
        u, saida = _user32(), []
        for c in _enumerar(self.h):
            k = classe(c)
            num = u.GetDlgCtrlID(ctypes.c_void_p(c)) & 0xFFFF
            marca = enviar(c, BM_GETCHECK) if k.upper() == "BUTTON" else 0
            saida.append((c, num, k, ler_texto(c, 2000), marca))
        return saida

    def _achar(self, chave, tipo: str) -> tuple[int, int]:
        for c, num, k, t, _m in self.controles():
            if k.upper().startswith(tipo) and (num == chave or t.replace("&", "").strip() == chave):
                return c, num
        raise LookupError(f"{self.titulo}: controle {chave!r} não achado")

    def clicar(self, chave) -> None:
        c, _ = self._achar(chave, "BUTTON")
        _user32().PostMessageW(c, BM_CLICK, 0, 0)
        time.sleep(0.25)

    def aba(self, i: int) -> None:
        """Mostra a aba `i` (0…) de um diálogo com abas (PSM_SETCURSEL); a aba só existe depois de mostrada."""
        enviar(self.h, 0x400 + 101, i)
        time.sleep(0.2)

    def escrever(self, numero: int, valor: str) -> None:
        c, num = self._achar(numero, "EDIT")
        enviar(c, WM_SETTEXT, 0, ctypes.create_unicode_buffer(valor))
        enviar(_user32().GetParent(c), WM_COMMAND, (EN_CHANGE << 16) | num, c)


def id_do_menu(hwnd: int, texto: str) -> int:
    u = _user32()

    def desce(m):
        for i in range(u.GetMenuItemCount(m)):
            b = ctypes.create_unicode_buffer(200)
            u.GetMenuStringW(m, i, b, 200, 0x400)
            sub = u.GetSubMenu(m, i)
            if sub:
                r = desce(sub)
                if r:
                    return r
            elif b.value.split("\t")[0] == texto:
                return u.GetMenuItemID(m, i)
        return 0
    m = u.GetMenu(hwnd)
    return desce(m) if m else 0


# --- editor -----------------------------------------------------------------------------------------------------------

class EditorProtendidas:
    MENU = "EAGLPRO.MEN"
    NOME = "o editor de lajes protendidas"

    def __init__(self, pasta: str | Path, planta: int, pacote_tqs: str | None = None):
        if not edificio_permitido(pasta):
            raise ValueError(f"só edifícios de teste C:\\TQS\\EST-…: {pasta}")
        self.pasta, self.planta, self.pacote = Path(pasta), planta, pacote_tqs
        self.proc = None
        self.hwnd = 0

    def __enter__(self):
        amb = dict(os.environ)
        if self.pacote:
            amb["PYTHONPATH"] = self.pacote
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 7                                     # minimizada, sem roubar o foco
        self.proc = subprocess.Popen([EAGW, f"/MENU:{self.MENU}", f"/APLIC:{self.planta:04d}"], cwd=self.pasta, env=amb,
                                     startupinfo=si)
        fim = time.time() + 90
        while time.time() < fim:
            for h in janelas(self.proc.pid):
                if classe(h) == "#32770":                      # pavimento sem protensão, licença etc.
                    d = Dialogo(h)
                    textos = [c[3] for c in d.controles()]
                    d.clicar("OK")
                    self._fechar()
                    raise RuntimeError(f"o editor abriu com um aviso: {textos}")
                if classe(h).startswith("Afx:") and "[Projeto" in ler_texto(h):
                    self.hwnd = h
            if self.hwnd and id_do_menu(self.hwnd, ID_LIGAR_BLOQUEANTE):
                break
            time.sleep(0.5)
        else:
            raise RuntimeError(f"{self.NOME} não abriu")
        time.sleep(3)
        _user32().PostMessageW(self.hwnd, WM_COMMAND, id_do_menu(self.hwnd, ID_LIGAR_BLOQUEANTE), 0)
        sys.path.insert(0, PONTE)
        import tqs_ponte                                       # cliente da Ponte Claude (instalada no TQS)
        self.ponte = tqs_ponte
        fim = time.time() + 20
        while time.time() < fim:
            # sem limpar: o cliente apaga o registro que ainda não atende, e o do editor é gravado antes de ele atender
            alvo = [e for e in tqs_ponte.listar(limpar=False) if int(e.get("pid", 0)) == self.proc.pid]
            if alvo:
                self.porta = int(alvo[0]["porta"])
                return self
            time.sleep(0.5)
        raise RuntimeError("a Ponte Claude não respondeu dentro do editor")

    def __exit__(self, *_):
        try:
            self.ponte.parar(porta=self.porta)
        except Exception as erro:                              # o editor pode já ter fechado
            print("ponte:", erro)
        time.sleep(1)
        self._fechar()

    def _fechar(self) -> None:
        """Fecha o editor; o que vale já foi salvo por comando, então «quer salvar?» leva «Não»."""
        time.sleep(1)
        for h in janelas(self.proc.pid):
            if classe(h).startswith("Afx:"):
                _user32().PostMessageW(h, WM_CLOSE, 0, 0)
        fim = time.time() + 20
        while self.proc.poll() is None and time.time() < fim:
            for d in self.dialogos():
                try:
                    d.clicar("Não")
                except LookupError:
                    print("diálogo ao fechar:", d.titulo, d.controles())
            time.sleep(0.5)
        if self.proc.poll() is None:
            print("o editor ficou aberto, processo", self.proc.pid)

    def exec(self, codigo: str, espera: float = 300):
        r = self.ponte.executar(codigo, porta=self.porta, timeout=espera)
        if not r.get("ok"):
            raise RuntimeError(r.get("erro"))
        return r.get("resultado")

    def comando(self, ident: str, entradas=(), dialogo=None, espera: float = 300) -> None:
        """Aciona `ident` com as `entradas` na fila (("p", x, y), ("s", texto), "enter", "esc"); se o comando abre
        diálogos, `dialogo(d)` atende cada um (até o comando acabar)."""
        linhas = []
        for e in entradas:
            if e == "enter":
                linhas.append("eag.entry.KeyEnter()")
            elif e == "esc":
                linhas.append("eag.entry.KeyEscape()")
            elif e[0] == "p":
                linhas.append(f"eag.entry.Point({float(e[1])!r}, {float(e[2])!r})")
            else:
                linhas.append(f"eag.entry.String({e[1]!r})")
        linhas.append(f"comando({ident!r})")
        erro: list[BaseException] = []

        def roda():
            try:
                self.exec("\n".join(linhas), espera)
            except BaseException as x:                         # noqa: BLE001 (devolvido a quem chamou)
                erro.append(x)
        fio = threading.Thread(target=roda, daemon=True)
        fio.start()
        fim = time.time() + espera
        while fio.is_alive() and time.time() < fim:
            for d in self.dialogos():
                if dialogo is None:
                    raise RuntimeError(f"diálogo inesperado em {ident}: {d.titulo!r} {d.controles()}")
                dialogo(d)
            fio.join(0.4)
        if fio.is_alive():
            raise TimeoutError(ident)
        if erro:
            raise erro[0]

    def dialogos(self) -> list[Dialogo]:
        return [Dialogo(h) for h in janelas(self.proc.pid) if h != self.hwnd and classe(h) == "#32770"]

    def mensagens(self) -> str:
        """O texto da janela de mensagens do editor."""
        for c in _enumerar(self.hwnd):
            if classe(c).startswith("RichEdit"):
                return ler_texto(c)
        return ""

    # --- RPUs ---------------------------------------------------------------------------------------------------------
    def criar_rpu(self, rpu: dict) -> None:
        def dados(d: Dialogo) -> None:
            if "RPU" not in d.titulo:
                raise RuntimeError(f"diálogo inesperado: {d.titulo!r} {d.controles()}")
            for i in (1, 2, 0):
                d.aba(i)
            d.escrever(CAMPO_LARGURA, f"{rpu['largura']:g}")
            for campo in ("borda_esquerda", "borda_direita", "alinhamento", "ancoragem"):
                d.clicar(BOTOES_RPU[campo, rpu[campo]])
            d.clicar("OK")
        self.comando("ID_MDVVERTC" if vertical(rpu) else "ID_MDVHORIZ")
        self.comando("ID_PAR_RPUS", dialogo=dados, espera=40)
        self.comando("ID_CCCRIARPU", [("p", x, y) for x, y in rpu["pontos"]] + ["enter"], espera=40)

    def confirmar(self, ident: str, espera: float = 600) -> None:
        """Comando que só pergunta: responde «Sim» (ou «OK») e mostra o texto de cada pergunta."""
        def sim(d: Dialogo) -> None:
            texto = " | ".join(t for _h, _n, k, t, _m in d.controles() if k == "Static" and t.strip())
            print(f"  {ident}: {texto[:160]!r}")
            if any(t == "Gravar relatório geral" and m for _h, _n, _k, t, m in d.controles()):
                d.clicar("Gravar relatório geral")             # ligado, abre um editor de texto por comando
            try:
                d.clicar("Sim")
            except LookupError:
                d.clicar("OK")
        self.comando(ident, dialogo=sim, espera=espera)

    def detalhar_e_calcular(self) -> None:
        """Detalhar todas, gerar todos os cabos, hiperestático (salva) e, com ele, detalhar de novo e salvar."""
        for ident in ("ID_CDETTODRPU", "ID_CREGNCABS", "ID_CCALCHIPER", "ID_CDETTODRPU", "ID_CCSALVEST"):
            self.confirmar(ident)


def rpus_gravadas(pasta: Path, planta: int) -> list:
    """Registros vivos do RPU-<nnnn>.DAT do pavimento (vazio se ainda não há RPU)."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from estructo.tqs import rpu_dat
    if not (Path(pasta) / f"FOR{planta:04d}.RPP").exists() or not (Path(pasta) / f"RPU-{planta:04d}.DAT").exists():
        return []
    return rpu_dat.ler_pavimento(pasta, planta)[1]


def numero_da_planta(pasta: Path) -> int:
    nums = {int(m.group(1)) for a in Path(pasta).iterdir() if (m := re.fullmatch(r"FOR(\d{4})\.GRE", a.name, re.I))}
    if len(nums) != 1:
        raise RuntimeError(f"pavimento sem grelha processada (ou com mais de uma): {pasta}")
    return nums.pop()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Lança no TQS as RPUs do pacote de ida do Estructo")
    ap.add_argument("ida", type=Path)
    ap.add_argument("edificio", type=Path, help=r"C:\TQS\EST-<nome>, já montado e processado")
    ap.add_argument("--pacote-tqs", help="pasta que contém o pacote Python TQS")
    ap.add_argument("--so-lancar", action="store_true", help="não detalha nem calcula o hiperestático (salva)")
    args = ap.parse_args(argv)
    dados = json.loads(args.ida.read_text(encoding="utf-8"))
    for p in dados["plantas"]:
        if not p.get("rpus"):
            continue
        pasta = args.edificio / p["nome"]
        planta = numero_da_planta(pasta)
        cantos = [r.cantos for r in rpus_gravadas(pasta, planta)]
        novas = [r for r in p["rpus"] if not ja_lancada(r, cantos)]
        print(f"{p['nome']}: {len(p['rpus'])} RPUs no pacote, {len(novas)} a lançar")
        for aviso in (a for r in novas for a in fora_do_padrao(r)):
            print("  AVISO", aviso)
        with EditorProtendidas(pasta, planta, args.pacote_tqs) as ed:
            for r in novas:
                ed.criar_rpu(r)
                print("  lançada", r["nome"])
            if args.so_lancar:
                ed.confirmar("ID_CCSALVEST")
            else:
                ed.detalhar_e_calcular()
            print(ed.mensagens().replace("\r\n", "\n")[-1500:])
        for g in rpus_gravadas(pasta, planta):
            print(f"  RPU {g.numero}: {g.comprimento:g} × {g.largura:g} cm, {g.num_cabos} cabos de "
                  f"{g.cordoalhas_por_cabo}, P∞ {g.forca_total:.1f} tf")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
