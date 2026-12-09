"""W.0: marcação da protensão da viga no modelador e fck dos elementos protendidos (pedidos do Eng. Rodrigo,
23/11/2026, thread «VIGA PROTENDIDA»; D-530 e D-531)."""
from __future__ import annotations

from estructo.modelo import ERRO, Edificio, Obra, Pavimento, Projeto, edificio_padrao, validar
from estructo.modelo import arquivo
from estructo.modelo import elementos as el


def _torre() -> Edificio:
    return Edificio("Torre", "Residencial", pavimentos=[
        Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8)])


def test_opcoes_de_protensao_da_viga():
    assert el.PROTENSAO_VIGA == ("Não", "Viga protendida", "Viga faixa protendida")
    v = el.Viga("V1")
    assert v.protensao == "Não" and not el.viga_protendida(v)
    v.protensao = "Viga faixa protendida"
    assert el.viga_protendida(v) and el.viga_faixa_protendida(v)
    v.protensao = "Viga protendida"
    assert el.viga_protendida(v) and not el.viga_faixa_protendida(v)


def test_protendida_antiga_vira_viga_protendida():
    """Arquivo antigo com «Protendida: sim» abre como «Viga protendida» e a marca antiga volta a False."""
    v = el.Viga("V1", protendida=True)
    assert v.protensao == "Viga protendida" and v.protendida is False and el.viga_protendida(v)


def test_opcao_de_protensao_desconhecida_e_erro():
    ed = _torre()
    ed.pavimentos[1].vigas.append(el.Viga("V1", pontos=[(0.0, 0.0), (6.0, 0.0)], protensao="Cabo"))
    p = Projeto(obra=Obra("Obra", autores=["A"]), edificios=[ed])
    assert any(pr.severidade == ERRO and pr.caminho.endswith(".protensao") for pr in validar(p))


def test_fck_dos_protendidos_e_pavimento_protendido():
    """Padrão C35 (NBR 6118:2023, tabela 7.1, concreto protendido na CAA II). D-530 (Eng. Rodrigo, 23/11/2026): a viga
    protendida usa o fck dos protendidos em qualquer planta; a planta marcada «Protendido» (lajes protendidas) passa
    vigas e lajes todas para esse fck, mesmo com fck próprio; os pilares ficam com o deles."""
    e = _torre()
    e.fck, e.fck_pilares = 30.0, 40.0
    terreo, tipo = e.pavimentos
    assert e.fck_protendidos == 35.0 and e.fck_protendido(tipo) == 35.0
    assert e.fck_do_pavimento(tipo) == 30.0
    tipo.fck = 25.0
    assert e.fck_do_pavimento(tipo) == 25.0 and e.fck_protendido(tipo) == 35.0
    tipo.protendido = True
    assert e.fck_do_pavimento(tipo) == 35.0 and e.fck_do_pavimento(tipo, pilares=True) == 40.0
    assert e.fck_do_pavimento(terreo) == 30.0
    e.fck_protendidos = 45.0
    assert e.fck_do_pavimento(tipo) == 45.0 and e.fck_protendido(terreo) == 35.0
    # Eng. Rodrigo, 09/12/2026: a viga protendida passa a ter classe própria (`fck_vigas_protendidas`)
    e.fck_vigas_protendidas = 40.0
    assert e.fck_protendido(terreo) == 40.0 and e.fck_do_pavimento(tipo) == 45.0


def test_fck_dos_protendidos_fora_das_classes_e_erro():
    e = _torre()
    e.fck_protendidos = 95.0
    p = Projeto(obra=Obra("Obra", autores=["A"]), edificios=[e])
    assert any(pr.severidade == ERRO and pr.caminho.endswith("fck_protendidos") for pr in validar(p))


def test_protensao_e_fck_gravados_no_arquivo(tmp_path):
    p = Projeto(obra=Obra("Obra", autores=["A"]))
    ed = edificio_padrao(p)
    p.edificios.append(ed)
    ed.fck_protendidos = 40.0
    pav = ed.pavimentos[-1]
    pav.protendido = True
    pav.vigas.append(el.Viga("V1", pontos=[(0.0, 0.0), (6.0, 0.0)], protensao="Viga faixa protendida"))
    lido = arquivo.abrir(arquivo.salvar(p, tmp_path / "p.estr"))
    ed2 = lido.edificios[0]
    (v,) = [v for pv in ed2.pavimentos for v in pv.vigas]
    assert ed2.pavimentos[-1].protendido and ed2.fck_do_pavimento(ed2.pavimentos[-1]) == 40.0
    assert ed2.fck_protendidos == 40.0 and v.protensao == "Viga faixa protendida" and v.protendida is False
