"""VI.11d2: variantes do modelo-padrão de transição para isolar a parada sem mensagem do FXEXTME do TQS na planta
Transição (lição do HANDOFF: «isolar por variantes, uma peça por vez»). Grava um ida.json por variante, com 1 tipo
(rápido no TQS), e as versões altas que cabem no limite de 20 pavimentos do TQS do notebook.

Variantes (EST-OP-TRV-<n>):
- 0 base com 1 tipo (deve parar como a curta);
- 1 P2 e P4 nascendo na fundação (sem pilar nascendo em viga);
- 2 P2 e P4 na V1, sem as vigas V6 e V8 da Transição (pilar sem cruzamento de vigas embaixo);
- 3 só a V1 da Transição baixa para 30 × 90;
- 4 P3 e P8 retangulares (sem o «Poligonal» por planta);
- 5 sem os pilares do Ático nascendo em laje;
- 6 como a 5, mas em modelo IV (o modelo VI é a causa?);
- 7 P2 e P4 com 25 × 25 (como o P16 da obra-padrão, que nasce na V5 e processa);
- 8 como a 7, em modelo IV e sem o Ático (a mesma situação do P16 da obra-padrão);
- 9 P2 e P4 na fundação e P7 e P9 nascendo na V5 (viga interna) da Transição;
- 10 só o P2 nascendo na V1 (P4 na fundação): um pilar só na viga, como o P16;
- 11 só o P7 nascendo na V5 (P2 e P4 na fundação);
- 12 base com P2 e P4 renumerados P20 e P21 (os pilares que nascem em viga com número acima dos outros, como o P16
  da obra-padrão, que processa) e lançados por último;
- 13 base com os nomes de sempre, mas P2 e P4 lançados por último (só a ordem de criação muda);
- 14 base com P2 e P4 renumerados P20 e P21, na ordem de criação de sempre (só o número muda);
- 15 como a 2 (sem V6 e V8 na Transição), com as lajes da Transição unidas onde a viga saiu (painéis de 12 m em x):
  o pilar nasce num nó só da V1, sem viga cruzando;
- 16 base com a seção de cada pilar igual em todos os lances (a do 1º lance): um trecho só por pilar, como quase
  todos os da obra-padrão;
- 17 base com sapatas isoladas no lugar dos blocos (a obra-padrão, que processa, tem sapatas sob os pilares de borda);
- 22 como a 4 e a 16 juntas: P3 e P8 retangulares e seção única por pilar;
- 23 como a 22, sem o Ático, em modelo IV e com sapatas (o mais perto da obra-padrão que o modelo chega);
- 24 base com a V1 da Transição de 20 cm de largura (o P2 e o P4, de 25 cm em y, passam a sair da viga, como o P2 da
  TRC-1, que processa; na base o pilar fica todo dentro da largura de 30 cm da V1);
- 25 base com P2 e P4 de 40 cm em y (mais largos que a V1 de 30 cm);
- 26 base com a V1 da Transição de 20 × 60, a da obra-padrão;
- 27 como a 26, sem o Ático e na malha da obra-padrão (vãos de 5 m em x e em y, planta 20 × 10 m);
- 28 como a 26, sem o Ático, mais um P20 25 × 25 nascendo no meio do vão da V5 da Transição (x = 9 m, um nó só da
  V5, como o P16 da obra-padrão) e a V9 15 × 40 em x = 9 m nas plantas de cima, apoiada nele.

Controles a partir da obra-padrão (EST-OP-TRC-<n>), para chegar à parada pelo outro lado:
- 1 o P2 (borda, x = 5, sobre a V1 e no cruzamento com a V6) nasce na V1 da Transição, sem a sapata;
- 2 o P8 (interno, x = 10, no cruzamento da V5 com a V7) nasce na V5 da Transição, sem o bloco;
- 3 como a 1, com a V1 da Transição de 30 cm de largura (o P2, de 25 cm em y, fica dentro da viga);
- 4 como a 1, com a V1 da Transição de 30 × 130 (a da TRV-0);
- 5 como a 1, com o P4 também nascendo na V1 (dois pilares na mesma viga, como nas TRV);
- 6 como a 5, sem a escada do Piso 2 (a TRV não tem escada);
- 7 como a 5, com um Tipo só (sem repetição, como a TRV de 1 tipo);
- 8 como a 5, sem o P16 (nenhum pilar nascendo em meio de vão, só nos encontros em «T» da V1).

Uso: python -m tools.bench.variantes_transicao <pasta> [variantes...]   (n, Cn ou Tn = modelo-padrão com n tipos; padrão: todas, mais as altas)
"""
from __future__ import annotations

import sys
from pathlib import Path


def _variante(n: int):
    from estructo.modelo.elementos import sincronizar_lances
    from tools import obra_padrao_trans_tqs as ot
    if n == 27:
        xs, ys, ot.XS, ot.YS = ot.XS, ot.YS, (0.0, 5.0, 10.0, 15.0, 20.0), (0.0, 5.0, 10.0)
        try:
            proj = ot.projeto_transicao(1)
        finally:
            ot.XS, ot.YS = xs, ys
    else:
        proj = ot.projeto_transicao(1)
    e = proj.edificios[0]
    e.nome = f"OP TRV {n}"
    pav = {p.nome: p for p in e.pavimentos}
    pil = {p.nome: p for p in e.pilares}
    def na_fundacao(*nomes):
        for nome in nomes:
            p = pil[nome]
            p.nasce_pavimento_id, p.nasce_em = pav["Fundação"].id, "Pilar, sapata, bloco, tubulão ou cortina"
            sincronizar_lances(e, p)

    def na_viga(*nomes):
        for nome in nomes:
            p = pil[nome]
            p.nasce_pavimento_id, p.nasce_em = pav["Transição"].id, "Viga"
            sincronizar_lances(e, p)
            pav["Fundação"].blocos = [b for b in pav["Fundação"].blocos if p.id not in b.pilares]
    if n in (9, 11):
        na_fundacao("P2", "P4")
        na_viga("P7", "P9") if n == 9 else na_viga("P7")
    elif n == 10:
        na_fundacao("P4")
    if n == 16:
        for p in e.pilares:
            b, h, pol = p.lances[0].b, p.lances[0].h, p.lances[0].poligono
            for lc in p.lances:
                lc.b, lc.h = b, h
                if pol is not None:
                    lc.poligono = list(pol)
    if n == 14:
        pil["P2"].nome, pil["P4"].nome = "P20", "P21"
    if n in (12, 13):
        for nome, novo in (("P2", "P20"), ("P4", "P21")):
            p = pil[nome]
            e.pilares.remove(p)
            e.pilares.append(p)
            if n == 12:
                p.nome = novo
    if n == 1:
        for nome in ("P2", "P4"):
            p = pil[nome]
            p.nasce_pavimento_id, p.nasce_em = pav["Fundação"].id, "Pilar, sapata, bloco, tubulão ou cortina"
            sincronizar_lances(e, p)
    elif n == 2:
        trans = pav["Transição"]
        trans.vigas = [v for v in trans.vigas if v.nome not in ("V6", "V8")]
    elif n == 15:
        from tools.obra_padrao_comum import laje_painel
        from tools.obra_padrao_trans_tqs import CARGAS, ESPESSURA
        trans = pav["Transição"]
        trans.vigas = [v for v in trans.vigas if v.nome not in ("V6", "V8")]
        g, q = CARGAS["Transição"]
        trans.lajes = [laje_painel(f"L{k}", x0, y0, x0 + 12.0, y0 + 6.0, ESPESSURA["Transição"], g, q)
                       for k, (x0, y0) in enumerate(((0.0, 0.0), (0.0, 6.0), (12.0, 0.0), (12.0, 6.0)), start=1)]
    elif n == 3:
        v1 = next(v for v in pav["Transição"].vigas if v.nome == "V1")
        v1.b, v1.h = 0.30, 0.90
    elif n == 4:
        for nome in ("P3", "P8"):
            p = pil[nome]
            p.forma = "Retangular"
            for lc in p.lances:
                lc.poligono = None
    if n in (5, 6, 8, 27, 28):
        e.pilares = [p for p in e.pilares if p.nasce_em != "Laje"]
        e.pavimentos.remove(pav["Ático"])
    if n in (6, 8):
        e.modelo_estrutural = "IV"
    if n in (17, 23):
        _sapatas_no_lugar_dos_blocos(e, pav["Fundação"])
    if n in (22, 23):
        for nome in ("P3", "P8"):
            pil[nome].forma = "Retangular"
        for p in e.pilares:
            b, h = p.lances[0].b, p.lances[0].h
            for lc in p.lances:
                lc.b, lc.h, lc.poligono = b, h, None
    if n == 23:
        e.pilares = [p for p in e.pilares if p.nasce_em != "Laje"]
        e.pavimentos.remove(pav["Ático"])
        e.modelo_estrutural = "IV"
    if n == 28:
        _pilar_no_meio_da_v5(e, pav)
    if n in (26, 27, 28):
        v1 = next(v for v in pav["Transição"].vigas if v.nome == "V1")
        v1.b, v1.h = 0.20, 0.60
    if n == 24:
        next(v for v in pav["Transição"].vigas if v.nome == "V1").b = 0.20
    if n == 25:
        for nome in ("P2", "P4"):
            for lc in pil[nome].lances:
                lc.h = 0.40
    if n in (7, 8):
        for nome in ("P2", "P4"):
            for lc in pil[nome].lances:
                lc.b, lc.h = 0.25, 0.25
    return proj


def _pilar_no_meio_da_v5(e, pav) -> None:
    """P20 nascendo no meio do vão da V5 da Transição (x = 9 m) e a V9 em x = 9 m nas plantas de cima (TRV-28)."""
    from estructo.modelo.elementos import Pilar, Viga, sincronizar_lances
    from tools.obra_padrao_comum import laje_painel
    from tools.obra_padrao_trans_tqs import CARGAS, ESPESSURA
    x = 9.0
    p = Pilar("P20", x=x, y=6.0, nasce_pavimento_id=pav["Transição"].id, morre_pavimento_id=pav["Cobertura"].id)
    p.nasce_em = "Viga"
    sincronizar_lances(e, p)
    for lc in p.lances:
        lc.b, lc.h = 0.25, 0.25
    e.pilares.append(p)
    for nome in ("Piso 2", "Tipo", "Cobertura"):
        pl = pav[nome]
        pl.vigas.append(Viga("V9", b=0.15, h=0.40, pontos=[(x, 0.0), (x, 12.0)]))
        fora = [lj for lj in pl.lajes if min(c[0] for c in lj.contorno) == 6.0 and max(c[0] for c in lj.contorno) == 12.0]
        g, q = CARGAS[nome]
        for lj in fora:
            y0, y1 = min(c[1] for c in lj.contorno), max(c[1] for c in lj.contorno)
            pl.lajes.remove(lj)
            for a, b in ((6.0, x), (x, 12.0)):
                pl.lajes.append(laje_painel("", a, y0, b, y1, ESPESSURA[nome], g, q))
        for k, lj in enumerate(pl.lajes, start=1):
            lj.nome = f"L{k}"


def _sapatas_no_lugar_dos_blocos(e, fund) -> None:
    from estructo.modelo import sapatas as sp
    ids = [i for b in fund.blocos for i in b.pilares]
    fund.blocos = []
    for k, i in enumerate(ids, start=1):
        fund.sapatas.append(sp.sapata_sob_pilares(e, fund.id, [i], "Isolada", aba=0.60, altura=0.60, nome=f"S{k}"))


def _controle(n: int):
    """Obra-padrão (processa no TQS) com um pilar da malha passando a nascer numa viga da Transição."""
    from tools.obra_padrao_tqs import projeto_padrao
    proj = projeto_padrao()
    e = proj.edificios[0]
    e.nome = f"OP TRC {n}"
    pav = {p.nome: p for p in e.pavimentos}
    nomes = {2: ["P8"], 5: ["P2", "P4"], 6: ["P2", "P4"], 7: ["P2", "P4"], 8: ["P2", "P4"]}.get(n, ["P2"])
    if n == 8:
        e.pilares = [p for p in e.pilares if p.nome != "P16"]
    if n == 6:
        pav["Piso 2"].escadas = []
    elif n == 7:
        pav["Tipo"].repeticoes = 1
        pav["Cobertura"].cota = pav["Tipo"].cota + 3.0
    v1 = next(v for v in pav["Transição"].vigas if v.nome == "V1")
    if n == 3:
        v1.b = 0.30
    elif n == 4:
        v1.b, v1.h = 0.30, 1.30
    for p in (p for p in e.pilares if p.nome in nomes):
        _nasce_na_viga(e, pav, p)
    return proj


def _nasce_na_viga(e, pav, p) -> None:
    from estructo.modelo.elementos import sincronizar_lances
    p.nasce_pavimento_id, p.nasce_em = pav["Transição"].id, "Viga"
    sincronizar_lances(e, p)
    fund = pav["Fundação"]
    fund.blocos = [b for b in fund.blocos if p.id not in b.pilares]
    fund.sapatas = [s for s in fund.sapatas if p.id not in s.pilares]


def main(argv: list[str]) -> int:
    from tools.obra_padrao_prot_tqs import projeto_protendidas
    from tools.obra_padrao_trans_tqs import projeto_transicao
    from tools.tqs_ponte.rodada_pb8 import _gravar_ida
    pasta = Path(argv[1])
    pedidas = argv[2:] or [str(n) for n in (*range(18), 22, 23, 24, 25, 26, 27, 28)] + [f"C{k}" for k in range(1, 9)]
    for a in pedidas:
        if a.upper().startswith("T"):          # o modelo-padrão com N tipos (D-2400: já com o P20)
            _gravar_ida(projeto_transicao(int(a[1:])), pasta / f"EST-OP-TRANS-{a[1:]}")
        elif a.upper().startswith("C"):
            _gravar_ida(_controle(int(a[1:])), pasta / f"EST-OP-TRC-{a[1:]}")
        else:
            _gravar_ida(_variante(int(a)), pasta / f"EST-OP-TRV-{a}")
    if len(argv) <= 2:                       # versões altas no limite de 20 pavimentos acima da fundação
        _gravar_ida(projeto_transicao(16), pasta / "EST-OP-TRANSICAO-16")
        _gravar_ida(projeto_protendidas(19), pasta / "EST-OP-PROTENDIDAS-19")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
