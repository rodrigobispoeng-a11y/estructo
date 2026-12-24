"""Cria um DWG do TQS com ferros inteligentes a partir do pacote neutro do Estructo (D-1765). Roda FORA do Estructo, no
Python que tem o pacote oficial do TQS instalado (`from TQS import TQSDwg`), com as DLLs do TQS da máquina.

Uso (na máquina do TQS):
    python criar_dwg_eag.py <pacote.json ou pasta de pacotes> <pasta de saída> [--cobrimento 2.5] [--so-desenho]

Para cada pacote grava <pasta de saída>/<nome>.DWG: um desenho de armação do TQS (sistema «armação genérica», subsistema
13 «desenho de armação», como o exemplo oficial TSTFER.PY) na escala do detalhe, com:
- o desenho do detalhe (contorno, cortes, cotas explodidas, textos, cabos e tabela de protensão) em linhas, polilinhas,
  arcos, círculos e textos, cada camada do Estructo «N<número>-<nome>» no nível <número> do TQS, com a cor dela;
- cada ferro como ferro inteligente (`TQSDwg.SmartRebar`): reto com dobras (ICPFRT), estribo com a faixa de
  distribuição ao longo da viga (ICPSTR + RebarDistrAdd) e os outros como ferro genérico pelos vértices (ICPFGN).
  As posições (N) são as do detalhe do Estructo (que, com a passiva do TQS, são as do desenho do TQS).

O que não se conseguir criar como ferro inteligente vai como polilinha no nível do ferro, e o motivo sai no relatório
<nome>.log. `--so-desenho` grava só o desenho (sem ferros inteligentes), para conferir o posicionamento.

Hipóteses a conferir no primeiro teste (D-1765): coordenadas do desenho em cm reais (como os desenhos de vigas do TQS);
o ponto de inserção do ferro reto (RebarLine) é o começo do trecho reto; ângulos em graus.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import traceback
from pathlib import Path

NIVEL_PADRAO = 1
NIVEL_FERROS = 223                  # «Barras na elevação» do Estructo, quando o ferro não traz nível


def nivel_da_camada(nome: str) -> int:
    """«N223-Barras...» → 223; «N229-Textos - faixa» → 229; outra camada → `NIVEL_PADRAO`."""
    if nome[:1] in "Nn":
        num = ""
        for c in nome[1:]:
            if not c.isdigit():
                break
            num += c
        if num and 0 < int(num) < 256:
            return int(num)
    return NIVEL_PADRAO


def _c(T, nome: str, padrao: int = 0) -> int:
    return getattr(T, nome, padrao)


class Criador:
    """Desenha um pacote num `TQSDwg.Dwg`. `T` é o módulo `TQSDwg` (nos testes, um falso que grava as chamadas)."""

    def __init__(self, T, dwg, pacote: dict, cobrimento: float = 2.5, log=print):
        self.T, self.dwg, self.p, self.cob, self.log = T, dwg, pacote, cobrimento, log
        self.falhas: list[str] = []

    # ------------------------------------------------------------------ desenho comum
    def niveis(self) -> None:
        lt = self.dwg.levelstable
        feitos = set()
        for nome, cor in self.p.get("camadas", {}).items():
            n = nivel_da_camada(nome)
            if n in feitos:
                continue
            feitos.add(n)
            try:
                if not lt.IsDefined(n):
                    lt.Create(n)
                lt.SetColor(n, int(cor) if 0 < int(cor) < 256 else 7)
            except Exception as erro:                  # noqa: BLE001
                self.falhas.append(f"nível {n} ({nome}): {erro}")

    def entidade(self, e: dict) -> None:
        d = self.dwg.draw
        d.level = nivel_da_camada(e.get("camada", "0"))
        t = e["t"]
        if t == "linha":
            (x1, y1), (x2, y2) = e["p"]
            d.Line(x1, y1, x2, y2)
        elif t == "poli":
            pts = list(e["p"])
            if e.get("fechada") and pts and pts[0] != pts[-1]:
                pts.append(pts[0])
            d.PolyStart()
            for x, y in pts:
                d.PolyEnterPoint(x, y)
            if e.get("hachura") == "SOLID":
                d.PolylineFilled()
            else:
                d.Polyline()
        elif t == "circulo":
            d.Circle(e["c"][0], e["c"][1], e["r"])
        elif t == "arco":
            d.Arc(e["c"][0], e["c"][1], e["r"], e["a0"], e["a1"])
        elif t == "texto":
            alinhamento = {0: "TQSDwg_ALIGN_LEFT", 1: "TQSDwg_ALIGN_CENTER", 2: "TQSDwg_ALIGN_RIGHT"}
            try:                                       # o alinhamento do DXF; sem a constante, à esquerda
                d.textAlignment = _c(self.T, alinhamento.get(int(e.get("halign", 0)), ""), 0)
            except Exception:                          # noqa: BLE001
                pass
            d.Text(e["p"][0], e["p"][1], e["h"], e.get("ang", 0.0), e["texto"])

    def desenho(self) -> None:
        self.niveis()
        for e in self.p.get("entidades", []):
            try:
                self.entidade(e)
            except Exception as erro:                  # noqa: BLE001
                self.falhas.append(f"{e.get('t')} em {e.get('camada')}: {erro}")

    # ------------------------------------------------------------------ ferros inteligentes
    def _comum(self, r, fs: list) -> None:
        """Posição, bitola e cobrimento; a quantidade da posição é a soma das vezes em que ela aparece no detalhe
        (o mesmo N em dois trechos, ou em duas faixas), e o multiplicador é o do grupo igualado («V1=V2», 2X)."""
        f = fs[0]
        r.mark = int(f["marca"])
        if f.get("tipo") == "estribo":                # seções (o estribo duplo é um de 4 ramos no TQS)
            r.quantity = sum(self.secoes(x["faixa"])[1] if x.get("faixa") else int(x["quantidade"]) for x in fs)
        else:
            r.quantity = sum(int(x["quantidade"]) * max(1, int(x.get("grupos", 1))) for x in fs)
        r.multiplier = int(self.p.get("multiplicador", 1) or 1)
        r.diameter = float(f["bitola"])
        r.cover = self.cob

    def reto(self, fs: list) -> None:
        T, g = self.T, fs[0]["reto"]
        r = T.SmartRebar(self.dwg)
        r.type = _c(T, "ICPFRT", 0)
        self._comum(r, fs)
        r.straightBarMainLength = g["reto"]
        r.straightBarLeftLength = g["dobra_esq"]
        r.straightBarRightLength = g["dobra_dir"]
        # dobras para cima: barra de baixo (positiva); para baixo: de cima (negativa)
        lado = g["lado_esq"] or g["lado_dir"]
        r.straightBarZone = _c(T, "ICPNEG", 1) if lado < 0 else _c(T, "ICPPOS", 0)
        for k, f in enumerate(fs):                    # uma linha por lugar em que a posição aparece
            x, y = f["reto"]["inicio"]
            r.RebarLine(x, y, 0.0, 1.0, 1 if k == 0 else 0, 1 if k == 0 else 0, 1, 0, NIVEL_FERROS, -1, -1)

    def estribo(self, fs: list) -> None:
        T, f = self.T, fs[0]
        bit = float(f["bitola"]) / 10.0
        r = T.SmartRebar(self.dwg)
        r.type = _c(T, "ICPSTR", 2)
        self._comum(r, fs)
        r.stirrupType = _c(T, "ICPENR", 0)
        # estribo duplo do detalhe («2x100 N10», dois estribos entrelaçados por seção, D-406/D-1011) = 4 ramos no TQS
        duplo = max([max(1, int(f.get("grupos", 1)))] + [self.secoes(x["faixa"])[2] for x in fs if x.get("faixa")])
        ramos = {2: "ICPNR4", 3: "ICPNR6"}.get(duplo, "ICPNR2")
        r.stirrupLegs = _c(T, ramos, {"ICPNR2": 0, "ICPNR4": 1, "ICPNR6": 2}[ramos])
        xs = [p[0] for p in f["pontos"]]
        ys = [p[1] for p in f["pontos"]]
        # o eixo do estribo no corte → a seção da viga (medida externa do estribo + 2 cobrimentos)
        r.stirrupSectionWidth = round(max(xs) - min(xs) + bit + 2 * self.cob, 1)
        r.stirrupSectionHeight = round(max(ys) - min(ys) + bit + 2 * self.cob, 1)
        faixas = [x["faixa"] for x in fs if x.get("faixa")]
        if faixas:
            r.spacing = faixas[0]["espacamento"]
        for k, x in enumerate(fs):                    # o estribo em cada corte em que aparece
            xs = [p[0] for p in x["pontos"]]
            ys = [p[1] for p in x["pontos"]]
            r.RebarLine(min(xs) - bit / 2 - self.cob, min(ys) - bit / 2 - self.cob, 0.0, 1.0, 1 if k == 0 else 0,
                        1 if k == 0 else 0, 1, 0, NIVEL_FERROS, -1, -1)
        for fx in faixas:                             # uma faixa por trecho; a quantidade é a soma das faixas
            (x1, y1), (x2, y2) = fx["p0"], fx["p1"]
            r.RebarDistrAdd(self.contagem(fx), 0.0, x1, y1, x2, y2, x1, y1 - 30.0, 1, 1, 1, 1, 1,
                            _c(T, "ICPCENTR_CENTRAD", 0), _c(T, "ICPQUEBR_SEMQUEBRA", 0), "", 0, 0, 1, 1, 0,
                            fx["espacamento"], 1.0)

    @staticmethod
    def secoes(fx: dict) -> tuple[int, int, int]:
        """(n, seções, estribos por seção) da faixa: n = ⌈L/s⌉ espaçamentos; a quantidade do detalhe conta as peças, e
        o estribo duplo («2x100», dois estribos entrelaçados por seção, D-406) tem o dobro de n ± 1 peças."""
        import math
        (x1, y1), (x2, y2) = fx["p0"], fx["p1"]
        n = math.ceil(math.hypot(x2 - x1, y2 - y1) / fx["espacamento"] - 1e-6)
        q = int(fx.get("quantidade") or 0)
        if q and q % 2 == 0 and q // 2 in (n - 1, n, n + 1) and q not in (n - 1, n, n + 1):
            return n, q // 2, 2
        return n, q, 1

    def contagem(self, fx: dict) -> int:
        """Como o TQS conta os estribos da faixa, para dar as seções do detalhe do Estructo: n + 1 seções →
        «espaçamentos + 1», n − 1 → «espaçamentos − 1», senão «espaçamentos»."""
        T = self.T
        n, q, _k = self.secoes(fx)
        if q == n + 1:
            return _c(T, "ICPE1P", 1)
        if q == n - 1:
            return _c(T, "ICPE1M", 2)
        return _c(T, "ICPESP", 0)

    def generico(self, fs: list) -> None:
        T = self.T
        r = T.SmartRebar(self.dwg)
        r.type = _c(T, "ICPFGN", 1)
        self._comum(r, fs)
        x0, y0 = fs[0]["pontos"][0]
        for x, y in fs[0]["pontos"]:
            r.GenRebarPoint(x - x0, y - y0, 0.0, 0, 1, 0)
        for k, f in enumerate(fs):
            x, y = f["pontos"][0]
            r.RebarLine(x, y, 0.0, 1.0, 1 if k == 0 else 0, 1 if k == 0 else 0, 1, 0, NIVEL_FERROS, -1, -1)

    def ferro(self, fs: list) -> None:
        """Um ferro inteligente para a posição: `fs` são os ferros do detalhe com o mesmo N e a mesma forma."""
        f = fs[0]
        try:
            if f.get("reto"):
                self.reto(fs)
            elif f.get("tipo") == "estribo" and not f.get("fechada") and len(f["pontos"]) >= 4:
                self.estribo(fs)
            else:
                self.generico(fs)
        except Exception as erro:                      # noqa: BLE001 (o ferro sai como polilinha, avisado)
            self.falhas.append(f"N{f.get('marca')}: ferro inteligente não criado ({erro}); saiu como polilinha")
            for x in fs:
                self.entidade({"t": "poli", "camada": f"N{NIVEL_FERROS}", "p": x["pontos"],
                               "fechada": x.get("fechada")})

    def posicoes(self) -> list[list]:
        """Os ferros do pacote juntos por posição: mesmo N, tipo, bitola e (no reto) a mesma forma."""
        grupos: dict = {}
        for f in self.p.get("ferros", []):
            r = f.get("reto") or {}
            forma = (r.get("reto"), *sorted((r.get("dobra_esq"), r.get("dobra_dir")))) if r else None
            grupos.setdefault((f["marca"], f["tipo"], f["bitola"], forma), []).append(f)
        return list(grupos.values())

    def tudo(self, so_desenho: bool = False) -> list[str]:
        self.desenho()
        if so_desenho:
            for f in self.p.get("ferros", []):
                self.entidade({"t": "poli", "camada": f"N{NIVEL_FERROS}", "p": f["pontos"],
                               "fechada": f.get("fechada")})
        else:
            for fs in self.posicoes():
                self.ferro(fs)
        return self.falhas


def criar(pacote_json: Path, saida: Path, cobrimento: float, so_desenho: bool) -> Path:
    from TQS import TQSDwg                              # o pacote oficial do TQS, só na máquina do TQS
    p = json.loads(pacote_json.read_text(encoding="utf-8"))
    dwg = TQSDwg.Dwg()
    dwg.settings.systemId = TQSDwg.IEDTAB
    dwg.settings.subSystemId = 13                      # «desenho de armação» (TSTFER.PY)
    dwg.settings.scale = float(p.get("escala", 50))
    falhas = Criador(TQSDwg, dwg, p, cobrimento).tudo(so_desenho)
    destino = saida / f"{pacote_json.stem}.DWG"
    atual = os.getcwd()
    os.chdir(saida)                                    # o SaveAs do exemplo grava na pasta atual
    try:
        dwg.file.SaveAs(destino.stem)
        dwg.file.Close()
    finally:
        os.chdir(atual)
    (saida / f"{pacote_json.stem}.log").write_text("\n".join(falhas) or "sem falhas", encoding="utf-8")
    print(f"{destino.name}: {len(p.get('ferros', []))} ferros, {len(falhas)} falha(s)", flush=True)
    return destino


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pacote")
    ap.add_argument("saida")
    ap.add_argument("--cobrimento", type=float, default=2.5, help="cobrimento dos estribos, cm")
    ap.add_argument("--so-desenho", action="store_true")
    ap.add_argument("--so", default=None, help="só o pacote deste nome (sem .json)")
    a = ap.parse_args(argv)
    origem = Path(a.pacote)
    pacotes = sorted(origem.glob("*.json")) if origem.is_dir() else [origem]
    if a.so:
        pacotes = [p for p in pacotes if p.stem == a.so]
    saida = Path(a.saida)
    saida.mkdir(parents=True, exist_ok=True)
    erros = 0
    for p in pacotes:
        try:
            criar(p, saida, a.cobrimento, a.so_desenho)
        except Exception:                              # noqa: BLE001
            erros += 1
            print(f"{p.name}: ERRO\n{traceback.format_exc()}", file=sys.stderr, flush=True)
    return 1 if erros else 0


if __name__ == "__main__":
    raise SystemExit(main())
