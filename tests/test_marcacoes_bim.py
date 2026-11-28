"""Marcações da vista 3D (nuvem, seta, linha, texto com chamada, desenho), pedido do Eng. Rodrigo de 27/11/2026.
Oráculos: geometria feita à mão em cada teste."""
import json
import math

import pytest

from estructo.desenho.marcacao_tela import chamada_texto, nuvem, ponta_seta
from estructo.modelo.anotacoes import Anotacao, Marcacao, validar_anotacao, validar_marcacao


def test_nuvem_em_volta_do_retangulo_com_arcos_para_fora():
    # retângulo 40 × 20 px, corda 10: 4 + 2 + 4 + 2 = 12 arcos de raio 5; cada arco é meio círculo sobre o lado
    pts = nuvem((0, 0), (40, 20), corda=10)
    assert pts[0] == pytest.approx((0.0, 0.0)) and pts[-1] == pytest.approx((0.0, 0.0), abs=1e-9)   # fechada
    # nada entra no retângulo: todo ponto está fora ou sobre a borda
    dentro = [p for p in pts if 1e-9 < p[0] < 40 - 1e-9 and 1e-9 < p[1] < 20 - 1e-9]
    assert dentro == []
    # o ponto mais afastado de cada arco do lado de baixo fica a um raio (5 px) abaixo do lado, no meio do trecho
    assert min(p[1] for p in pts) == pytest.approx(-5.0)
    assert max(p[1] for p in pts) == pytest.approx(25.0)
    assert min(p[0] for p in pts) == pytest.approx(-5.0) and max(p[0] for p in pts) == pytest.approx(45.0)
    assert (5.0, -5.0) in [pytest.approx(p) for p in pts]
    # cantos invertidos dão a mesma nuvem; retângulo sem altura não tem nuvem
    assert nuvem((40, 20), (0, 0), corda=10) == pytest.approx(pts)
    assert nuvem((0, 0), (40, 0)) == []


def test_ponta_da_seta_em_v_voltada_para_o_fim():
    # seta horizontal para +x terminando em (100, 0); abas de 10 px a 30°: (100 − 10 cos 30°, ± 10 sen 30°)
    a, b = ponta_seta((0, 0), (100, 0), tamanho=10, angulo=math.radians(30))
    esperado = {(round(100 - 10 * math.cos(math.radians(30)), 9), 5.0), (round(100 - 10 * math.cos(math.radians(30)), 9), -5.0)}
    assert {(round(a[0], 9), round(a[1], 9)), (round(b[0], 9), round(b[1], 9))} == esperado


def test_chamada_do_texto_chega_na_ponta_mais_perto_do_sublinhado():
    linha, canto, _ = chamada_texto((0, 0), (50, 30), 80)
    assert linha == [(0, 0), (50.0, 30.0), (130.0, 30.0)] and canto == (50.0, 30.0)
    linha, canto, _ = chamada_texto((0, 0), (-50, 30), 80)      # texto à esquerda: termina no ponto da chamada
    assert linha == [(0, 0), (-50.0, 30.0), (-130.0, 30.0)] and canto == (-130.0, 30.0)


def test_validacao_das_marcacoes():
    assert validar_marcacao(Marcacao("Nuvem", [(0, 0, 0), (1, 1, 1)])) == []
    assert validar_marcacao(Marcacao("Desenho", [(0, 0, 0), (1, 0, 0), (1, 1, 0)])) == []
    assert validar_marcacao(Marcacao("Seta", [(0, 0, 0)]))                       # faltou o fim
    assert validar_marcacao(Marcacao("Texto", [(0, 0, 0), (1, 1, 1)], ""))      # texto vazio
    assert validar_marcacao(Marcacao("Linha", [(0, 0, 0), (1, 1, 1)], cor="magenta"))
    assert validar_marcacao(Marcacao("Círculo", [(0, 0, 0), (1, 1, 1)]))
    a = Anotacao("Conferir viga", marcacoes=[Marcacao("Seta", [(0, 0, 0)])], camera={"foco": (0, 0, 0)})
    erros = validar_anotacao(a)
    assert any("seta" in e for e in erros) and any("Câmera" in e for e in erros)


def test_anotacao_com_marcacoes_vai_e_volta_do_arquivo():
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
    cam = {"foco": (1.0, 2.0, 3.0), "posicao": (10.0, -5.0, 8.0), "cima": (0.0, 0.0, 1.0), "campo": 49.0,
           "ortogonal": False}
    e = Edificio("Torre", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")])
    e.anotacoes.append(Anotacao("Verificar escada", origem="Vista 3D", disciplina="EST × ARQ", camera=cam,
                                marcacoes=[Marcacao("Nuvem", [(0.0, 0.0, 0.0), (2.0, 0.0, 3.0)]),
                                           Marcacao("Texto", [(1.0, 1.0, 1.0), (2.0, 2.0, 2.0)], "Conferir viga")]))
    p = Projeto(obra=Obra("X", autores=["Rodrigo"]), edificios=[e])
    texto = json.dumps(para_dicionario(p))
    lido = de_dicionario(json.loads(texto)).edificios[0].anotacoes[0]
    assert lido.camera == cam
    assert [m.tipo for m in lido.marcacoes] == ["Nuvem", "Texto"]
    assert lido.marcacoes[1].texto == "Conferir viga" and lido.marcacoes[0].pontos[1] == (2.0, 0.0, 3.0)
    assert validar_anotacao(lido) == []
