"""Q.7b: bloco flexível sob dois pilares, do pórtico à emissão.

Caso: P1 e P2 40 × 20 a 1,80 m (x = 0 e 1,80), vigas V1 com 200 kN/m no Térreo e na Cobertura; bloco B1 sob os dois,
3,70 × 1,90 × 0,60, 6 estacas ø40 em x = −0,6; 0,9; 2,4 e y = ±0,6 (no sistema do bloco, origem no meio dos pilares:
x = −1,5; 0; 1,5). Flexível pela D-211 (h = 0,60 < (3,70 − 0,40)/3 = 1,10).

Oráculos independentes:
- equilíbrio vertical à mão: ΣRz = N1 + N2 + γg·25·3,70·1,90·0,60 em cada combinação ELU;
- estática da parte além do corte x = 0,20 (linha da malha na borda da estaca do meio, que fica toda do lado
  negativo), com as reações do modelo: estacas E3 e E6 (x = 1,5, braço 1,30), P2 (x = 0,9, braço 0,70), peso do
  trecho 0,20 ≤ x ≤ 1,85 (γg·25·1,90·0,60·1,65 no braço 0,825), o momento My do P2 e as forças horizontais Vx do P2 no
  topo e ΣRx das estacas no fundo, a h/2 do centro da seção:
  M = (R3 + R6)·1,30 − N2·0,70 − P·0,825 − My2 − Vx2·h/2 + (Rx3 + Rx6)·h/2 (M > 0 traciona o fundo; My e Vx na
  convenção do contrato do bloco; Vx no topo puxa a fibra de cima da parte isolada, Rx no fundo a de baixo, por isso
  os sinais opostos; o sinal do Rx estava trocado na primeira versão, 27/11/2026, e passava pela tolerância porque
  Rx é pequeno). Tolerância 0,5 %: a reação horizontal sai no nó do centro da estaca.
"""
from __future__ import annotations

import sys

import pytest

sys.path.insert(0, __import__("os").path.dirname(__file__))

H = 0.60
PTS = [(x, y) for y in (-0.6, 0.6) for x in (-1.5, 0.0, 1.5)]


def caso():
    from test_grelha_pavimento import _pilar

    from estructo.fundacoes.blocos import arranjos as an
    from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto
    from estructo.modelo import blocos as bl
    from estructo.modelo import elementos as el
    ed = Edificio("Dois pilares", "Residencial", pavimentos=[
        Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Tipo"),
        Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    proj.obra = Obra("Dois pilares", autores=["A"])
    proj.criterios.append(Criterio("blocos_gama_n", 1.0, "edifício", ed.id))   # oráculos à mão sem o γn da D-704
    fund, ter, _cob = ed.pavimentos
    nasce = "Pilar, sapata, bloco, tubulão ou cortina"
    p1 = _pilar(ed, "P1", 0.0, 0.0, fund, ter, b=0.40, h=0.20, nasce_em=nasce)
    p2 = _pilar(ed, "P2", 1.8, 0.0, fund, ter, b=0.40, h=0.20, nasce_em=nasce)
    for pav in ed.pavimentos[1:]:
        v = el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (1.8, 0.0)], sem_peso_proprio=True)
        v.cargas.append(el.CargaAplicada(valor=200.0, descricao="parede"))
        pav.vigas.append(v)
    b = bl.bloco_sob_pilares(ed, fund.id, [p1.id, p2.id], an.livre(PTS), 0.40, nome="B1", altura=H,
                             embutimento=0.05)
    fund.blocos.append(b)
    return proj, ed, b


@pytest.fixture(scope="module")
def processado():
    from estructo.fundacoes.blocos import processamento as pb
    proj, ed, b = caso()
    return proj, ed, b, pb.processar(proj, ed)


def _elu(item):
    from estructo.fundacoes.blocos.cargas import ELU
    return [c for c in item.combinacoes if c.finalidade == ELU]


def test_dois_pilares_pelo_solido(processado):
    _proj, _ed, b, proc = processado
    item = proc.ordenados()[0]
    assert item.metodo == "flexível (sólido)" and item.erro is None, item.erro
    assert len(b.pilares) == 2 and set(_elu(item)[0].carregamento.esforcos) == {"P1", "P2"}
    assert item.armacao is not None


def test_equilibrio_vertical_a_mao(processado):
    item = processado[3].ordenados()[0]
    for c, r in zip(_elu(item), item.flexivel.resultados):
        n = sum(e.N for e in c.carregamento.esforcos.values())
        peso = c.carregamento.fator_peso_proprio * 25.0 * 3.70 * 1.90 * H
        assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(n + peso, rel=1e-6)


def test_momento_entre_os_pilares_pela_estatica(processado):
    item = processado[3].ordenados()[0]
    for c, r in zip(_elu(item), item.flexivel.resultados):
        e2 = c.carregamento.esforcos["P2"]
        R = r.reacoes
        peso = c.carregamento.fator_peso_proprio * 25.0 * 1.90 * H * 1.65
        M = ((R["E3"][2] + R["E6"][2]) * 1.30 - e2.N * 0.70 - peso * 0.825 - e2.My - e2.Vx * H / 2
             + (R["E3"][0] + R["E6"][0]) * H / 2)
        s = next(s for s in r.secoes if s.eixo == "x" and abs(s.posicao - 0.20) < 1e-6)
        assert s.M == pytest.approx(M, rel=5e-3), c.nome


def test_detalhar_verificar_emitir(processado, tmp_path):
    import ezdxf

    from estructo.aplicacoes import detalhar as dt
    from estructo.desenho import arvore_detalhes as ad
    from estructo.desenho import emitir as emt
    from estructo.desenho import verificacao as vf
    from estructo.modelo import comandos as cmd
    from estructo.modelo import emissao as em
    proj, ed, _b, proc = processado
    hist = cmd.Historico(proj)
    res = dt.detalhar(proj, ed, ("blocos",), blocos=proc)
    assert not [a for a in res.avisos if "partida" in a], res.avisos
    hist.executar(res.diferenca)
    docs = [d for d in ed.documentos if d.tipo == "armadura_fundacao" and d.nome.startswith("B1")]
    assert docs
    for d in docs:
        hist.executar(vf.verificar(ed, d.id))
    folha = em.Folha("Det. arm. blocos", "Armação de blocos", "A1", "")
    ed.folhas.append(folha)
    r = ad.puxar_com_continuacao(ed, folha.id, [d.id for d in docs], max_folhas=2)
    assert not r.nao_couberam
    hist.executar(r.diferenca)
    em.salvar_folha(folha)
    saida = emt.emitir(proj, ed, [folha.id], tmp_path, "27/11/2026")
    assert saida.folhas[0].status == em.EMITIDA
    dxf = next(p for p in saida.arquivos if p.lower().endswith(".dxf"))
    textos = [e.dxf.text for blk in ezdxf.readfile(dxf).blocks for e in blk.query("TEXT")]
    assert any("B1" in t for t in textos)
