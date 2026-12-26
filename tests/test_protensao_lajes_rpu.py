"""LP.1a: RPU e RTE das lajes protendidas no pavimento (domínio, comandos e arquivo).

Oráculos à mão em cada teste; o do espaçamento vem do próprio TQS (EST-LAJE-PROT, RPU 5, 05/12/2026: largura 2385 cm,
100 feixes, bordas de meio espaçamento, o painel da RPU mostra 23,9 cm).
"""
from __future__ import annotations

import pytest

from estructo.modelo import AVISO, ERRO
from estructo.modelo import comandos as cm
from estructo.modelo import protensao_lajes as pl
from estructo.modelo.protensao_lajes import RegiaoProtensaoUniforme as RPU
from estructo.modelo.protensao_lajes import RegiaoTransferenciaEsforcos as RTE


def _pts(pontos):
    """Pontos em lista plana, para comparar com pytest.approx (que não aceita lista de tuplas)."""
    return [float(c) for p in pontos for c in p]


def test_espacamento_como_o_tqs():
    """s = L / (N − 1 + fe + fd): bordas 1/2 → L/N; inteiras → L/(N+1); uma de cada → L/(N+0,5)."""
    r = RPU(pontos=[(0.0, 0.0), (20.30, 0.0)], largura=23.85, numero_cabos=100)
    assert pl.espacamento(r) == pytest.approx(0.2385)            # TQS: 23,9 cm
    r.borda_esquerda = r.borda_direita = "Inteiro"
    assert pl.espacamento(r) == pytest.approx(23.85 / 101)
    r.borda_direita = "1/2"
    assert pl.espacamento(r) == pytest.approx(23.85 / 100.5)
    assert pl.espacamento(r, 0) == 0.0


def test_posicoes_dos_cabos_e_tracados():
    """L = 1 m, 4 cabos, bordas 1/2, linha no eixo: s = 0,25; cabos a −0,375, −0,125, +0,125, +0,375 da linha.
    Linha (0,0)→(5,0): o cabo da esquerda (+0,375) vai de (0; 0,375) a (5; 0,375)."""
    r = RPU(pontos=[(0.0, 0.0), (5.0, 0.0)], largura=1.0, numero_cabos=4)
    assert pl.posicoes_dos_cabos(r) == pytest.approx([-0.375, -0.125, 0.125, 0.375])
    assert _pts(pl.tracados_em_planta(r)[-1]) == pytest.approx(_pts([(0.0, 0.375), (5.0, 0.375)]))
    # alinhada à esquerda: a faixa vai de 0 a +1 da linha → 0,125 … 0,875
    r.alinhamento = "Esquerda"
    assert pl.posicoes_dos_cabos(r) == pytest.approx([0.125, 0.375, 0.625, 0.875])
    # borda direita inteira: s = 1/(3 + 1 + 0,5) = 0,2222; primeiro cabo a um espaçamento inteiro da borda direita
    r.borda_direita = "Inteiro"
    s = 1.0 / 4.5
    assert pl.posicoes_dos_cabos(r) == pytest.approx([s, 2 * s, 3 * s, 4 * s])


def test_contorno_da_faixa():
    """Linha (0,0)→(10,0), largura 2: central = retângulo de y −1 a +1; à esquerda = de 0 a 2; à direita = de −2 a 0."""
    r = RPU(pontos=[(0.0, 0.0), (10.0, 0.0)], largura=2.0)
    assert _pts(pl.contorno(r)) == pytest.approx(_pts([(0, -1), (10, -1), (10, 1), (0, 1)]))
    r.alinhamento = "Esquerda"
    assert _pts(pl.contorno(r)) == pytest.approx(_pts([(0, 0), (10, 0), (10, 2), (0, 2)]))
    r.alinhamento = "Direita"
    assert _pts(pl.contorno(r)) == pytest.approx(_pts([(0, -2), (10, -2), (10, 0), (0, 0)]))
    assert pl.comprimento(r) == pytest.approx(10.0)
    assert pl.angulo_da_rpu(r) == pytest.approx(0.0)


def test_polilinha_deslocada_com_canto_em_esquadria():
    """L (0,0)→(10,0)→(10,10) deslocada 1 m para a esquerda: (0,1), (9,1), (9,10). A esquadria do canto é a
    interseção das retas y = 1 e x = 9."""
    assert _pts(pl.polilinha_deslocada([(0, 0), (10, 0), (10, 10)], 1.0)) == pytest.approx(_pts([(0, 1), (9, 1), (9, 10)]))
    assert _pts(pl.polilinha_deslocada([(0, 0), (10, 0), (10, 10)], -1.0)) == pytest.approx(_pts([(0, -1), (11, -1), (11, 10)]))


def _pavimento_com_laje(protendido=True):
    from estructo.modelo import Pavimento
    from estructo.modelo.elementos import Laje
    pav = Pavimento(nome="SUPERIOR", protendido=protendido)
    pav.lajes.append(Laje(nome="L1", contorno=[(0, 0), (20, 0), (20, 15), (0, 15)], espessura=0.20))
    return pav


def test_consistencia():
    """Sem problemas: nada. RTE somando 90 %: erro. RTE apontando RPU apagada: erro. RPU fora da laje: erro.
    Pavimento sem a marca de protendido: aviso."""
    pav = _pavimento_com_laje()
    r = RPU(nome="RPU 1", pontos=[(0, 7.5), (20, 7.5)], largura=15.0, numero_cabos=60)
    pav.rpus.append(r)
    pav.rtes.append(pl.rte_do_contorno_da_rpu(r))
    assert pl.consistencia(pav) == []
    pav.rtes[0].divisao[r.id] = 90.0
    assert [(g, m.split(":")[0]) for g, _, m in pl.consistencia(pav)] == [(ERRO, "RTE RPU 1")]
    pav.rtes[0].divisao = {"nao-existe": 100.0}
    assert any("não existe" in m for _, _, m in pl.consistencia(pav))
    pav.rtes.clear()
    pav.rpus.append(RPU(nome="RPU 2", pontos=[(30, 0), (40, 0)], largura=1.0))
    assert [(g, i) for g, i, _ in pl.consistencia(pav)] == [(ERRO, pav.rpus[1].id)]
    pav.rpus.pop()
    pav.protendido = False
    assert [g for g, _, _ in pl.consistencia(pav)] == [AVISO]


def test_rte_do_contorno_da_rpu():
    """Opção <C> do TQS: o contorno da RPU, ângulo 0 e 100 % para ela."""
    r = RPU(pontos=[(0, 0), (4, 0)], largura=2.0)
    t = pl.rte_do_contorno_da_rpu(r)
    assert _pts(t.contorno) == pytest.approx(_pts([(0, -1), (4, -1), (4, 1), (0, 1)]))
    assert t.divisao == {r.id: 100.0} and t.angulo_projecao == 0.0


def test_criar_copiar_espelhar_desfazer_e_arquivo(tmp_path):
    """RPU e RTE são elementos do pavimento: criar é comando de domínio (desfazer volta), copiar leva a RTE para a
    cópia da RPU, espelhar pela reta x = 5 leva (0,0)→(4,0) alinhada à esquerda (faixa em y de 0 a 1) para
    (10,0)→(6,0) alinhada à direita, que cobre a mesma faixa refletida (y de 0 a 1), e o arquivo grava e relê."""
    from estructo.modelo import arquivo
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes)
    r = RPU(nome="RPU 1", pontos=[(0.0, 0.0), (4.0, 0.0)], largura=1.0, alinhamento="Esquerda",
            borda_esquerda="Inteiro", numero_cabos=4, hiperestatico_calculado=True)
    t = pl.rte_do_contorno_da_rpu(r, "RTE 1")
    for obj in (r, t):
        cm.aplicar(ed, cm.criar(ed, obj, pav.id))
    assert pav.rpus == [r] and pav.rtes == [t]

    copia = cm.copiar(ed, [r.id, t.id], 0.0, 5.0)
    cm.aplicar(ed, copia)
    r2, t2 = pav.rpus[1], pav.rtes[1]
    assert r2.pontos == [(0.0, 5.0), (4.0, 5.0)] and not r2.hiperestatico_calculado
    assert t2.divisao == {r2.id: 100.0} and _pts(t2.contorno[:1]) == pytest.approx([0.0, 5.0])
    cm.reverter(ed, copia)
    assert pav.rpus == [r]

    esp = cm.espelhar(ed, [r.id], (5.0, 0.0), (5.0, 1.0))
    cm.aplicar(ed, esp)
    r3 = pav.rpus[-1]
    assert _pts(r3.pontos) == pytest.approx(_pts([(10.0, 0.0), (6.0, 0.0)]))
    assert (r3.alinhamento, r3.borda_esquerda, r3.borda_direita) == ("Direita", "1/2", "Inteiro")
    ys = sorted({round(y, 9) for _, y in pl.contorno(r3)})
    assert ys == pytest.approx([0.0, 1.0])
    cm.reverter(ed, esp)

    caminho = tmp_path / "rpu.estr"
    arquivo.salvar(proj, caminho)
    pav2 = next(p for p in arquivo.abrir(caminho).edificios[0].pavimentos if p.id == pav.id)
    assert pav2.rpus == [r] and pav2.rtes == [t]
    assert isinstance(pav2.rpus[0].pontos[0], tuple)


def test_validacao_recusa_dados_fora_do_dominio():
    from estructo.modelo.protensao_lajes import validar_rpu, validar_rte
    assert validar_rpu(RPU(pontos=[(0, 0), (1, 0)]), "r") == []
    erros = validar_rpu(RPU(alinhamento="Torto", largura=0.0, ancoragem="X", cordoalhas_por_cabo=0), "r")
    assert {e.caminho for e in erros} == {"r.alinhamento", "r.largura", "r.ancoragem", "r.cordoalhas_por_cabo"}
    assert [e.caminho for e in validar_rte(RTE(divisao={"a": -5.0}), "t")] == ["t.divisao"]
