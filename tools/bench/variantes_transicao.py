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
  todos os da obra-padrão.

Uso: python -m tools.bench.variantes_transicao <pasta> [variantes...]   (padrão: todas, mais as altas)
"""
from __future__ import annotations

import sys
from pathlib import Path


def _variante(n: int):
    from estructo.modelo.elementos import sincronizar_lances
    from tools.obra_padrao_trans_tqs import projeto_transicao
    proj = projeto_transicao(1)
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
    if n in (5, 6, 8):
        e.pilares = [p for p in e.pilares if p.nasce_em != "Laje"]
        e.pavimentos.remove(pav["Ático"])
    if n in (6, 8):
        e.modelo_estrutural = "IV"
    if n in (7, 8):
        for nome in ("P2", "P4"):
            for lc in pil[nome].lances:
                lc.b, lc.h = 0.25, 0.25
    return proj


def main(argv: list[str]) -> int:
    from tools.obra_padrao_prot_tqs import projeto_protendidas
    from tools.obra_padrao_trans_tqs import projeto_transicao
    from tools.tqs_ponte.rodada_pb8 import _gravar_ida
    pasta = Path(argv[1])
    pedidas = [int(a) for a in argv[2:]] or list(range(17))
    for n in pedidas:
        _gravar_ida(_variante(n), pasta / f"EST-OP-TRV-{n}")
    if len(argv) <= 2:                       # versões altas no limite de 20 pavimentos acima da fundação
        _gravar_ida(projeto_transicao(16), pasta / "EST-OP-TRANSICAO-16")
        _gravar_ida(projeto_protendidas(19), pasta / "EST-OP-PROTENDIDAS-19")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
