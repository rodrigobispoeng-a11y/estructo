"""J.20a (pedido do Eng. Rodrigo, 11/11/2026 20h22): detalhes típicos numa biblioteca com categorias, inseridos na
planta como bloco. Oráculo: transformação feita à mão, P = base + R(θ)·(f·p), f = N/escala (D-89)."""
from __future__ import annotations

import math

import pytest

from estructo.desenho import detalhes_tipicos as dt
from estructo.modelo.elementos import DesenhoPlanta


def _detalhe() -> dt.DetalheTipico:
    return dt.DetalheTipico(
        nome="Gancho", categoria="Vigas", escala=20,
        primitivas=[dt.Primitiva("Linha", [(0.0, 0.0), (1.0, 0.0)]),
                    dt.Primitiva("Círculo", [(0.5, 0.0)], raio=0.1),
                    dt.Primitiva("Arco", [(0.0, 0.0)], raio=0.2, inicio=0.0, varredura=math.pi / 2),
                    dt.Primitiva("Polilinha", [(0.0, 0.0), (0.0, 0.4), (0.4, 0.4)], fechada=True)],
        anotacoes=[DesenhoPlanta(tipo="Texto", texto="N1", pontos=[(0.2, 0.3)], altura_texto=2.5),
                   DesenhoPlanta(tipo="Cota linear", pontos=[(0.0, 0.0), (1.0, 0.0), (0.5, -0.2)],
                                 orientacao="horizontal")])


def test_fator_iguala_o_tamanho_no_papel():
    # 1 m do objeto a 1:20 sai com 50 mm no papel; a 1:50, 50 mm no papel são 2,5 m no modelo → f = 50/20
    assert dt.fator(50, 20) == pytest.approx(2.5)
    assert dt.fator(100, 20) == pytest.approx(5.0)
    assert dt.fator(20, 20) == pytest.approx(1.0)


def test_expandir_a_90_graus_numa_planta_1_50():
    d = dt.desenho_de_insercao(_detalhe(), (10.0, 5.0), math.pi / 2)
    prims, anots = dt.expandir(d, 50)
    linha, circ, arco, poli = prims
    # à mão: f = 2,5; R(90°)(x, y) = (−y, x); (1; 0) → (0; 2,5) → (10; 7,5)
    assert linha.pontos[0] == pytest.approx((10.0, 5.0)) and linha.pontos[1] == pytest.approx((10.0, 7.5))
    assert circ.pontos[0] == pytest.approx((10.0, 6.25)) and circ.raio == pytest.approx(0.25)
    assert arco.raio == pytest.approx(0.5) and arco.inicio == pytest.approx(math.pi / 2)
    assert arco.varredura == pytest.approx(math.pi / 2)
    # (0; 0,4) → (0; 1) → (−1; 0) → (9; 5); (0,4; 0,4) → (1; 1) → (−1; 1) → (9; 6)
    assert poli.pontos[1] == pytest.approx((9.0, 5.0)) and poli.pontos[2] == pytest.approx((9.0, 6.0)) and poli.fechada
    (texto, t0), (cota, c0) = anots
    # (0,2; 0,3) → (0,5; 0,75) → (−0,75; 0,5) → (9,25; 5,5); texto a 90°, altura em mm de papel igual
    assert texto.pontos[0] == pytest.approx((9.25, 5.5)) and texto.angulo == pytest.approx(math.pi / 2)
    assert texto.altura_texto == 2.5 and t0.pontos[0] == (0.2, 0.3)
    assert texto.id == f"{d.id}#0"
    # a cota horizontal do detalhe, girada 90°, mede na vertical da planta
    assert cota.tipo == "Cota linear" and cota.orientacao == "vertical"
    assert cota.pontos[1] == pytest.approx((10.0, 7.5)) and c0.pontos[1] == (1.0, 0.0)


def test_mudar_a_escala_da_planta_muda_so_a_geometria():
    d = dt.desenho_de_insercao(_detalhe(), (0.0, 0.0))
    p50, a50 = dt.expandir(d, 50)
    p100, a100 = dt.expandir(d, 100)
    assert p100[0].pontos[1] == pytest.approx((5.0, 0.0)) and p50[0].pontos[1] == pytest.approx((2.5, 0.0))
    assert a100[0][0].altura_texto == a50[0][0].altura_texto == 2.5


def test_cota_linear_girada_30_graus_vira_alinhada_com_a_mesma_medida():
    d = dt.desenho_de_insercao(_detalhe(), (0.0, 0.0), math.radians(30))
    _p, anots = dt.expandir(d, 20)                       # f = 1: o comprimento é a medida
    cota, _ = anots[1]
    assert cota.tipo == "Cota alinhada"
    assert math.dist(cota.pontos[0], cota.pontos[1]) == pytest.approx(1.0)
    assert cota.pontos[1] == pytest.approx((math.cos(math.radians(30)), math.sin(math.radians(30))))


def test_de_selecao_volta_ao_local_e_ida_e_volta():
    # na planta a 1:50, o desenho a 1:20 foi feito 2,5× maior; base em (10; 5)
    linha = dt.Primitiva("Linha", [(10.0, 5.0), (12.5, 5.0)])
    circ = dt.Primitiva("Círculo", [(11.25, 5.0)], raio=0.25)
    texto = DesenhoPlanta(tipo="Texto", texto="N1", pontos=[(10.5, 5.75)])
    det = dt.de_selecao("Gancho", "Vigas", 50, (10.0, 5.0), [linha, circ], [texto], escala=20)
    assert det.primitivas[0].pontos[0] == pytest.approx((0.0, 0.0)) and det.primitivas[0].pontos[1] == pytest.approx((1.0, 0.0))
    assert det.primitivas[1].raio == pytest.approx(0.1) and det.anotacoes[0].pontos[0] == pytest.approx((0.2, 0.3))
    assert det.anotacoes[0].id != texto.id and linha.pontos[0] == (10.0, 5.0)     # cópia; o original não muda
    prims, anots = dt.expandir(dt.desenho_de_insercao(det, (10.0, 5.0)), 50)
    assert prims[0].pontos[1] == pytest.approx((12.5, 5.0)) and anots[0][0].pontos[0] == pytest.approx((10.5, 5.75))


def test_cota_amarrada_vira_solta_no_detalhe():
    cota = DesenhoPlanta(tipo="Cota alinhada", pontos=[(0.0, 0.0), (1.0, 0.0), (0.5, 0.2)], ancoras=["v1|0", ""],
                         cadeia="c1")
    det = dt.de_selecao("C", "Gerais", 20, (0.0, 0.0), [], [cota])
    assert det.anotacoes[0].ancoras == [] and det.anotacoes[0].cadeia == ""


def test_validacao_recusa_o_que_nao_e_detalhe():
    assert dt.validar_detalhe(dt.DetalheTipico(nome="", primitivas=[dt.Primitiva("Linha", [(0, 0), (1, 0)])]))
    assert dt.validar_detalhe(dt.DetalheTipico(nome="Vazio"))
    assert dt.validar_detalhe(dt.DetalheTipico(nome="E", escala=0, primitivas=[dt.Primitiva("Linha", [(0, 0), (1, 0)])]))
    assert dt.validar_primitiva(dt.Primitiva("Círculo", [(0, 0)], raio=0.0))
    assert dt.validar_primitiva(dt.Primitiva("Arco", [(0, 0)], raio=1.0, varredura=0.0))
    assert dt.validar_primitiva(dt.Primitiva("Spline", [(0, 0)]))
    assert dt.validar_primitiva(dt.Primitiva("Polilinha", [(0, 0), (1, 0)], fechada="sim"))
    assert dt.validar_primitiva(dt.Primitiva("Linha", [(0, 0), (1, 0)], raio="x"))
    dentro = DesenhoPlanta(tipo="Detalhe", pontos=[(0.0, 0.0)], conteudo=dt.para_dict(_detalhe()))
    assert dt.validar_detalhe(dt.DetalheTipico(nome="D", anotacoes=[dentro]))     # detalhe dentro de detalhe não
    assert dt.validar_detalhe(_detalhe()) == []


def test_biblioteca_categorias_e_arquivo(tmp_path):
    caminho = tmp_path / ("escritorio" + dt.EXTENSAO)
    b = dt.abrir(caminho)                                           # não existe: vazia com as categorias padrão
    assert b.detalhes == [] and "Vigas" in b.categorias
    dt.criar_categoria(b, "Escadas metálicas")
    with pytest.raises(ValueError):
        dt.criar_categoria(b, "vigas")                              # repetida, sem diferença de maiúsculas
    dt.adicionar(b, _detalhe())
    with pytest.raises(ValueError):
        dt.adicionar(b, _detalhe())                                 # mesmo nome na mesma categoria
    with pytest.raises(ValueError):
        dt.apagar_categoria(b, "Vigas")                             # tem detalhe
    dt.renomear_categoria(b, "Vigas", "Vigas e cintas")
    assert b.detalhes[0].categoria == "Vigas e cintas"
    dt.gravar(b, caminho)
    lida = dt.abrir(caminho)
    assert lida.categorias == b.categorias and len(lida.detalhes) == 1
    det = lida.detalhes[0]
    assert det.primitivas[0].pontos == [(0.0, 0.0), (1.0, 0.0)] and det.anotacoes[1].tipo == "Cota linear"
    assert [d.nome for d in dt.da_categoria(lida, "Vigas e cintas")] == ["Gancho"]


def test_arquivo_estranho_e_recusado(tmp_path):
    ruim = tmp_path / "x.json"
    ruim.write_text('{"formato": "outro"}')
    with pytest.raises(dt.ArquivoInvalido):
        dt.abrir(ruim)
    caminho = tmp_path / "b.json"
    dt.gravar(dt.BibliotecaDetalhes(detalhes=[_detalhe()]), caminho)
    texto = caminho.read_text().replace('"fechada": true', '"fechada": true, "inventado": 1')
    caminho.write_text(texto)
    with pytest.raises(dt.ArquivoInvalido):
        dt.abrir(caminho)
    import json
    dados = {"formato": dt.FORMATO, "versao_formato": 1, "categorias": [], "detalhes": {}, "extra": 1}
    caminho.write_text(json.dumps(dados))
    with pytest.raises(dt.ArquivoInvalido, match="desconhecidos"):
        dt.abrir(caminho)
    del dados["extra"]
    caminho.write_text(json.dumps(dados))
    with pytest.raises(dt.ArquivoInvalido, match="detalhes"):
        dt.abrir(caminho)


def test_detalhe_na_planta_grava_valida_e_gira_com_o_comando(tmp_path):
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto, arquivo, validar
    from estructo.modelo import comandos as cm
    e = Edificio("Torre", "Residencial", pavimentos=[Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    pav = e.pavimentos[0]
    d = dt.desenho_de_insercao(_detalhe(), (1.0, 2.0))
    cm.aplicar(e, cm.criar(e, d, pav.id))
    proj = Projeto(obra=Obra("O", autores=["A"]), edificios=[e])
    assert not [p for p in validar(proj) if "conteudo" in p.caminho]
    caminho = tmp_path / ("o" + arquivo.EXTENSAO)
    arquivo.salvar(proj, caminho)
    lido = arquivo.abrir(caminho).edificios[0].pavimentos[0].desenhos
    assert lido[0].tipo == "Detalhe" and dt.de_dict(lido[0].conteudo).nome == "Gancho"
    cm.aplicar(e, cm.girar(e, [d.id], (1.0, 2.0), math.pi / 2))
    girado = pav.desenhos[0]
    assert girado.angulo == pytest.approx(math.pi / 2) and girado.pontos[0] == pytest.approx((1.0, 2.0))
    ruim = DesenhoPlanta(tipo="Detalhe", pontos=[(0.0, 0.0)], conteudo={"nome": "x"})
    from estructo.modelo.elementos import validar_desenho
    assert validar_desenho(ruim, "d")
    assert validar_desenho(DesenhoPlanta(tipo="Texto", texto="a", pontos=[(0.0, 0.0)], conteudo={"a": 1}), "d")


def _edificio_com_inseridos():
    """Dois pavimentos: o Gancho inserido duas vezes no Tipo (uma girada) e uma na Cobertura; outro detalhe no Tipo."""
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo import comandos as cm
    e = Edificio("Torre", "Residencial", pavimentos=[Pavimento("Tipo", 3.0, 3.0, "Tipo"),
                                                     Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    gancho = _detalhe()
    outro = dt.DetalheTipico(nome="Outro", primitivas=[dt.Primitiva("Linha", [(0, 0), (1, 1)])])
    tipo, cob = e.pavimentos
    for k, (d, pav) in enumerate([(dt.desenho_de_insercao(gancho, (1.0, 2.0)), tipo),
                                  (dt.desenho_de_insercao(gancho, (5.0, 2.0), math.pi / 2), tipo),
                                  (dt.desenho_de_insercao(gancho, (0.0, 0.0)), cob),
                                  (dt.desenho_de_insercao(outro, (9.0, 9.0)), tipo)]):
        d.nome = f"DT{k + 1}"                       # como a inserção pela tela (`_inserir_detalhe`) nomeia
        cm.aplicar(e, cm.criar(e, d, pav.id))
    return e, gancho


def test_redefinir_detalhes_inseridos_troca_o_conteudo_e_mantem_a_posicao():
    """P.2c: o conteúdo novo (linha de 2 m em vez de 1 m, nome novo) entra nos três inseridos do Gancho; ponto e
    ângulo de cada um ficam; o Outro não muda; um Ctrl+Z volta tudo."""
    from estructo.modelo import comandos as cm
    e, gancho = _edificio_com_inseridos()
    inseridos = cm.detalhes_inseridos(e, gancho.id)
    assert [(pav, d.pontos[0]) for pav, d in inseridos] == [
        (e.pavimentos[0].id, (1.0, 2.0)), (e.pavimentos[0].id, (5.0, 2.0)), (e.pavimentos[1].id, (0.0, 0.0))]
    novo = dt.de_dict(dt.para_dict(gancho))
    novo.nome = "Gancho revisado"
    novo.primitivas[0].pontos = [(0.0, 0.0), (2.0, 0.0)]
    from estructo.modelo import Obra, Projeto
    h = cm.Historico(Projeto(obra=Obra("O", autores=["A"]), edificios=[e]))
    h.executar(cm.redefinir_detalhes(e, novo))
    for _pav, d in cm.detalhes_inseridos(e, gancho.id):
        assert dt.de_dict(d.conteudo).primitivas[0].pontos == [(0.0, 0.0), (2.0, 0.0)]
        assert d.texto == "Gancho revisado" and d.nome.startswith("DT")      # o nome do inserido fica
    assert e.pavimentos[0].desenhos[1].angulo == pytest.approx(math.pi / 2)
    assert dt.de_dict(e.pavimentos[0].desenhos[2].conteudo).nome == "Outro"      # o terceiro do Tipo
    h.desfazer()
    assert all(dt.de_dict(d.conteudo).primitivas[0].pontos == [(0.0, 0.0), (1.0, 0.0)]
               for _p, d in cm.detalhes_inseridos(e, gancho.id))


def test_redefinir_so_os_escolhidos_e_recusas():
    from estructo.modelo import comandos as cm
    e, gancho = _edificio_com_inseridos()
    novo = dt.de_dict(dt.para_dict(gancho))
    novo.primitivas[0].pontos = [(0.0, 0.0), (3.0, 0.0)]
    escolhido = cm.detalhes_inseridos(e, gancho.id)[2][1].id                  # só o da Cobertura
    dif = cm.redefinir_detalhes(e, novo, ids=[escolhido])
    assert [x.id for x in dif.alterados] == [escolhido]
    assert cm.diferenca_do_inserido(cm.detalhes_inseridos(e, gancho.id)[0][1], novo)      # conteúdo diferente
    assert not cm.diferenca_do_inserido(cm.detalhes_inseridos(e, gancho.id)[0][1], gancho)
    with pytest.raises(cm.ComandoRecusado, match="nenhum"):
        cm.redefinir_detalhes(e, dt.DetalheTipico(nome="Solto", primitivas=novo.primitivas))
    with pytest.raises(cm.ComandoRecusado, match="nada muda"):
        cm.redefinir_detalhes(e, gancho)


def test_inserido_igual_depois_de_salvar_e_abrir_o_projeto(tmp_path):
    """Revisão da P.2c: depois de salvar e abrir, os pontos do conteúdo voltam como listas; o inserido continua igual
    ao detalhe (nada muda, o comando recusa) e só a mudança real conta."""
    from estructo.modelo import Obra, Projeto, arquivo
    from estructo.modelo import comandos as cm
    e, gancho = _edificio_com_inseridos()
    caminho = tmp_path / ("o" + arquivo.EXTENSAO)
    arquivo.salvar(Projeto(obra=Obra("O", autores=["A"]), edificios=[e]), caminho)
    lido = arquivo.abrir(caminho).edificios[0]
    inseridos = cm.detalhes_inseridos(lido, gancho.id)
    assert len(inseridos) == 3 and not any(cm.diferenca_do_inserido(d, gancho) for _p, d in inseridos)
    with pytest.raises(cm.ComandoRecusado, match="nada muda"):
        cm.redefinir_detalhes(lido, gancho)
    renomeado = dt.de_dict(dt.para_dict(gancho))
    renomeado.nome = "Gancho B"                     # só o nome do detalhe: muda o texto dos inseridos
    assert all(cm.diferenca_do_inserido(d, renomeado) for _p, d in inseridos)
