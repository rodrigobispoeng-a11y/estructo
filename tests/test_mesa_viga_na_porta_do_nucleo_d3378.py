"""D-3378 (VI.11g3): mesa colaborante da viga que cruza as duas paredes de um núcleo em U, com o poço do elevador atrás dela.

Oráculo: TQS V26.8, EST-OP-NUCLEO, V5 (20 × 50, laje de 14 cm): BCs do VIGAS/RELGER.LST 0,43 (P6 à parede), 0,46 (porta) e 0,43 m, e bf 0,464 da
porta no FOR0001.POR. À mão (NBR 6118, 14.6.2.2 e 14.6.2.4), com dois apoios contínuos, bf = bw + 2 · 0,1 · 0,6 · ℓ:
- porta: ℓ = 2,00 m livres + 2 · mín(0,20/2; 0,3 · 0,50) = 2,20 m; bf = 0,20 + 0,12 · 2,20 = 0,464 m;
- lados: ℓ = de 6,15 a 7,80 m (1,65) + 0,15 (mín(0,30/2; 0,15)) + 0,10 = 1,90 m; bf = 0,20 + 0,12 · 1,90 = 0,428 m."""

from estructo.analitico import portico as pt
from tools.obra_padrao_nucleo_tqs import projeto_nucleo


def test_mesa_da_v5_nas_paredes_do_nucleo():
    proj = projeto_nucleo()
    ed = proj.edificios[0]
    viga = next(v for p in ed.pavimentos for v in p.vigas if v.nome == "V5")
    s = pt.gerar(proj, ed)
    secoes = {x.id: dict(x.dimensoes) for x in s.secoes}
    larguras = {}
    for b in s.barras:
        for o in b.origem:
            if o.elemento_id == viga.id and o.motivo == "trecho_viga" and o.intervalo is not None:
                meio, d = sum(o.intervalo) / 2, secoes[b.secao_id]
                larguras.setdefault(sum(meio > x for x in (6.0, 7.9, 10.1, 12.0)), set()).add(
                    round(0.20 + d.get("b_esq", 0.0) + d.get("b_dir", 0.0), 3))
    assert larguras[2] == {0.464}
    assert larguras[1] == larguras[3] == {0.428}
