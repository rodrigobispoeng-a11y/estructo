"""C.9.3: Fundação no edifício novo, campos de identificação e datas, cota absoluta.

Decisões do Eng. Rodrigo (05/11/2026). Só domínio, sem Qt.
"""
import json
import math
from dataclasses import fields
from datetime import datetime

import pytest

from estructo.modelo import (
    AVISO, ERRO, CotaInvalida, Edificio, Incendio, Obra, Pavimento, Projeto, TIPO_FUNDACAO,
    carimbo_data_hora, marcar_alteracao_edificio, novo_edificio, validar,
)
from estructo.modelo.arquivo_provisorio import abrir, de_dicionario, para_dicionario, salvar

AGORA = datetime(2026, 11, 5, 14, 30, 0)
AGORA_ISO = "2026-11-05T14:30:00"


def _caminhos(problemas, severidade=ERRO):
    return {p.caminho for p in problemas if p.severidade == severidade}


def _projeto(edificio: Edificio) -> Projeto:
    # TRRF e avaliador da ATP preenchidos só para não gerar avisos alheios a este item
    # (incêndio, C.6; ATP, C.9.5). Nenhuma expectativa do C.9.3 muda.
    if not edificio.atp_responsavel:
        edificio.atp_responsavel = "Avaliador de teste"
    return Projeto(obra=Obra(nome="Obra", autores=["Eng. Rodrigo"]), edificios=[edificio],
                   incendio=Incendio(60, "exemplo de teste"))


def torre() -> Edificio:
    # Oráculo manual (cotas em m), de baixo para cima:
    #   Fundação  cota 0,00  h 0,00 (mesma cota do Térreo, por definição)
    #   Térreo    cota 0,00  h 3,00            → topo 0,00 + 3,00 = 3,00
    #   Tipo      cota 3,00  h 2,88 × 10       → topo 3,00 + 10 × 2,88 = 31,80
    #   Cobertura cota 31,80 h 3,00
    return Edificio("Torre", pavimentos=[
        Pavimento("Fundação", 0.0, 0.0, "Fundação"),
        Pavimento("Térreo", 0.0, 3.0, "Térreo"),
        Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=10),
        Pavimento("Cobertura", 31.80, 3.0, "Cobertura"),
    ])


# --- (a) edifício novo com Fundação ----------------------------------------------------------

def test_novo_edificio_comeca_com_fundacao():
    e = novo_edificio("Torre B", agora=AGORA)
    assert e.nome == "Torre B"
    assert len(e.pavimentos) == 1
    f = e.pavimentos[0]
    assert (f.nome, f.tipo, f.cota, f.altura, f.repeticoes) == ("Fundação", TIPO_FUNDACAO, 0.0, 0.0, 1)
    assert e.criado_em == e.modificado_em == AGORA_ISO
    assert _caminhos(validar(_projeto(e))) == set()


def test_novo_edificio_nome_padrao_e_relogio():
    antes = datetime.now().replace(microsecond=0)
    e = novo_edificio()
    depois = datetime.now()
    assert e.nome == "Edifício"
    assert antes <= datetime.fromisoformat(e.criado_em) <= depois
    assert e.criado_em == e.modificado_em
    assert novo_edificio().id != novo_edificio().id


def test_torre_com_fundacao_e_valida():
    assert _caminhos(validar(_projeto(torre()))) == set()
    assert _caminhos(validar(_projeto(torre())), AVISO) == set()


@pytest.mark.parametrize("tipo", ["Térreo", "Tipo", "Cobertura", "Outro"])
def test_altura_zero_so_na_fundacao(tipo):
    e = Edificio("T", pavimentos=[Pavimento("P", 0.0, 0.0, tipo)])
    assert "edificios[0].pavimentos[0].altura" in _caminhos(validar(_projeto(e)))


@pytest.mark.parametrize("tipo", ["Fundação", "Térreo", "Tipo", "Cobertura", "Outro"])
def test_altura_negativa_sempre_erro(tipo):
    e = Edificio("T", pavimentos=[Pavimento("P", 0.0, -0.5, tipo)])
    assert "edificios[0].pavimentos[0].altura" in _caminhos(validar(_projeto(e)))


def test_fundacao_com_altura_positiva_continua_valida():
    # Fundação 0,00 h 1,50 → Térreo em 0,00 + 1,50 = 1,50
    e = Edificio("T", pavimentos=[Pavimento("Fundação", 0.0, 1.5, "Fundação"),
                                  Pavimento("Térreo", 1.5, 3.0, "Térreo")])
    assert _caminhos(validar(_projeto(e))) == set()


def test_fundacao_altura_zero_com_repeticoes_e_erro():
    e = torre()
    e.pavimentos[0].repeticoes = 2
    assert "edificios[0].pavimentos[0].repeticoes" in _caminhos(validar(_projeto(e)))


def test_cota_repetida_entre_pavimentos_de_altura_nao_nula_continua_erro():
    e = torre()
    e.pavimentos.append(Pavimento("Mezanino", 0.0, 3.0, "Outro"))
    assert "edificios[0].pavimentos[4].cota" in _caminhos(validar(_projeto(e)))


def test_duas_fundacoes_de_altura_zero_na_mesma_cota_e_erro():
    e = torre()
    e.pavimentos.append(Pavimento("Fundação 2", 0.0, 0.0, "Fundação"))
    assert "edificios[0].pavimentos[4].cota" in _caminhos(validar(_projeto(e)))


def test_instancias_com_fundacao_altura_zero():
    # Mesmo se a Fundação vier depois do Térreo na lista, ela é a primeira (mesma cota, h = 0).
    e = torre()
    e.pavimentos.reverse()
    inst = e.instancias()
    assert [i.nome for i in inst[:3]] == ["Fundação", "Térreo", "Tipo 1"]
    assert [(i.cota, i.altura) for i in inst[:2]] == [(0.0, 0.0), (0.0, 3.0)]
    assert len(inst) == 1 + 1 + 10 + 1
    assert inst[-1].nome == "Cobertura" and inst[-1].cota == pytest.approx(31.80)


def test_encadear_cotas_com_fundacao_altura_zero():
    # Fundação em 0,00 h 0 → Térreo 0,00 + 0 = 0,00 → Tipo 0,00 + 3,00 = 3,00
    # → Cobertura 3,00 + 10 × 2,88 = 31,80. Cotas iniciais bagunçadas, Fundação no fim da lista.
    e = Edificio("T", pavimentos=[
        Pavimento("Térreo", 0.0, 3.0, "Térreo"),
        Pavimento("Tipo", 5.0, 2.88, "Tipo", repeticoes=10),
        Pavimento("Cobertura", 40.0, 3.0, "Cobertura"),
        Pavimento("Fundação", 0.0, 0.0, "Fundação"),
    ])
    e.encadear_cotas()
    cotas = {p.nome: p.cota for p in e.pavimentos}
    assert cotas == pytest.approx({"Fundação": 0.0, "Térreo": 0.0, "Tipo": 3.0, "Cobertura": 31.80})
    assert _caminhos(validar(_projeto(e))) == set()


# --- (b) título, descrição, datas e número do projeto ---------------------------------------

def test_campos_novos_tem_padrao_vazio():
    e = Edificio()
    assert (e.titulo, e.descricao, e.criado_em, e.modificado_em) == ("", "", "", "")
    assert Projeto().numero == ""
    assert Edificio("Torre", "", [], [], []).titulo == ""   # chamadas posicionais antigas


def test_marcar_alteracao_atualiza_so_modificado_em():
    e = novo_edificio("T", agora=AGORA)
    depois = datetime(2026, 11, 6, 9, 0, 5)
    assert marcar_alteracao_edificio(e, depois) == "2026-11-06T09:00:05"
    assert e.modificado_em == "2026-11-06T09:00:05" and e.criado_em == AGORA_ISO
    assert e.marcar_alteracao("2026-11-07T10:00:00") == "2026-11-07T10:00:00"
    assert e.modificado_em == "2026-11-07T10:00:00"


def test_carimbo_recusa_texto_fora_de_iso():
    with pytest.raises(ValueError):
        carimbo_data_hora("05/11/2026")
    with pytest.raises(TypeError):
        carimbo_data_hora(20261105)


def test_campos_novos_ida_e_volta(tmp_path):
    e = novo_edificio("Torre", agora=AGORA)
    e.titulo, e.descricao = "Residencial Bispo — Torre A", "Linha 1\nLinha 2 com acentuação"
    projeto = _projeto(e)
    projeto.numero = "2026-031"
    caminho = salvar(projeto, tmp_path / "c93.estructo.json")
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    ed = dados["projeto"]["edificios"][0]
    assert dados["projeto"]["numero"] == "2026-031"
    assert (ed["titulo"], ed["criado_em"], ed["modificado_em"]) == (e.titulo, AGORA_ISO, AGORA_ISO)
    assert ed["pavimentos"][0]["altura"] == 0.0 and ed["pavimentos"][0]["tipo"] == "Fundação"
    assert abrir(caminho) == projeto


def test_arquivo_antigo_sem_campos_novos_abre_com_padroes_vazios():
    projeto = _projeto(torre())
    dados = para_dicionario(projeto)
    del dados["projeto"]["numero"]
    for campo in ("titulo", "descricao", "criado_em", "modificado_em"):
        del dados["projeto"]["edificios"][0][campo]
    reaberto = de_dicionario(dados)
    e = reaberto.edificios[0]
    assert (reaberto.numero, e.titulo, e.descricao, e.criado_em, e.modificado_em) == ("", "", "", "", "")
    assert _caminhos(validar(reaberto)) == set()


@pytest.mark.parametrize("campo", ["titulo", "descricao", "criado_em", "modificado_em"])
@pytest.mark.parametrize("valor", [None, 3, ["x"]])
def test_campo_de_texto_com_tipo_errado_e_erro(campo, valor):
    e = torre()
    setattr(e, campo, valor)
    assert f"edificios[0].{campo}" in _caminhos(validar(_projeto(e)))


@pytest.mark.parametrize("valor", [None, 31, 2026.0])
def test_numero_do_projeto_deve_ser_texto(valor):
    projeto = _projeto(torre())
    projeto.numero = valor
    assert "numero" in _caminhos(validar(projeto))


@pytest.mark.parametrize("campo", ["criado_em", "modificado_em"])
@pytest.mark.parametrize("valor", ["05/11/2026", "ontem", "2026-13-01T00:00:00"])
def test_data_fora_de_iso_e_aviso(campo, valor):
    e = torre()
    setattr(e, campo, valor)
    problemas = validar(_projeto(e))
    assert f"edificios[0].{campo}" in _caminhos(problemas, AVISO)
    assert _caminhos(problemas) == set()


@pytest.mark.parametrize("valor", ["2026-11-05", "2026-11-05T14:30", "2026-11-05T14:30:00"])
def test_datas_iso_aceitas(valor):
    e = torre()
    e.criado_em = e.modificado_em = valor
    assert _caminhos(validar(_projeto(e)), AVISO) == set()


def test_alteracao_anterior_a_criacao_e_aviso():
    e = torre()
    e.criado_em, e.modificado_em = "2026-11-05T14:30:00", "2026-11-04T08:00:00"
    assert "edificios[0].modificado_em" in _caminhos(validar(_projeto(e)), AVISO)


# --- (c) cota absoluta ------------------------------------------------------------------------

def test_definir_cota_de_uma_repeticao_desloca_o_edificio():
    # Oráculo manual: Tipo 3 (k = 3) hoje em 3,00 + (3 − 1) × 2,88 = 8,76.
    # delta = 812,40 − 8,76 = 803,64. Cotas novas:
    #   Fundação  0,00 + 803,64 = 803,64
    #   Térreo    0,00 + 803,64 = 803,64
    #   Tipo      3,00 + 803,64 = 806,64 (base = 812,40 − 2 × 2,88 = 806,64, confere)
    #   Cobertura 31,80 + 803,64 = 835,44
    #   Tipo 3 = 806,64 + 2 × 2,88 = 812,40; Tipo 10 = 806,64 + 9 × 2,88 = 832,56
    e = torre()
    tipo = e.pavimentos[2]
    delta = e.definir_cota_absoluta(tipo.id, 812.40, repeticao=3)
    assert delta == pytest.approx(803.64, abs=1e-9)
    assert [p.cota for p in e.pavimentos] == pytest.approx([803.64, 803.64, 806.64, 835.44], abs=1e-9)
    assert [p.altura for p in e.pavimentos] == [0.0, 3.0, 2.88, 3.0]
    assert [p.repeticoes for p in e.pavimentos] == [1, 1, 10, 1]
    por_nome = {i.nome: i.cota for i in e.instancias()}
    assert por_nome["Tipo 3"] == pytest.approx(812.40, abs=1e-9)
    assert por_nome["Tipo 10"] == pytest.approx(832.56, abs=1e-9)
    assert _caminhos(validar(_projeto(e))) == set()
    assert _caminhos(validar(_projeto(e)), AVISO) == set()


def test_definir_cota_repeticao_padrao_e_negativa():
    # Térreo (k = 1) em −1,20: delta = −1,20 − 0,00 = −1,20.
    # Fundação −1,20; Térreo −1,20; Tipo 3,00 − 1,20 = 1,80; Cobertura 31,80 − 1,20 = 30,60.
    e = torre()
    delta = e.definir_cota_absoluta(e.pavimentos[1].id, -1.20)
    assert delta == pytest.approx(-1.20)
    assert [p.cota for p in e.pavimentos] == pytest.approx([-1.20, -1.20, 1.80, 30.60], abs=1e-9)


def test_definir_cota_ida_e_volta_restaura():
    e = torre()
    original = [p.cota for p in e.pavimentos]
    tipo = e.pavimentos[2]
    e.definir_cota_absoluta(tipo.id, 812.40, repeticao=3)
    e.definir_cota_absoluta(tipo.id, 8.76, repeticao=3)
    assert [p.cota for p in e.pavimentos] == pytest.approx(original, abs=1e-9)


@pytest.mark.parametrize("repeticao", [0, 11, -1, True, 2.0, "3"])
def test_definir_cota_repeticao_fora_da_faixa(repeticao):
    e = torre()
    antes = [p.cota for p in e.pavimentos]
    with pytest.raises(CotaInvalida, match="repetição"):
        e.definir_cota_absoluta(e.pavimentos[2].id, 812.40, repeticao=repeticao)
    assert [p.cota for p in e.pavimentos] == antes


def test_definir_cota_pavimento_sem_repeticao_aceita_so_1():
    e = torre()
    with pytest.raises(CotaInvalida, match=r"1\.\.1"):
        e.definir_cota_absoluta(e.pavimentos[3].id, 100.0, repeticao=2)


def test_definir_cota_id_inexistente():
    e = torre()
    with pytest.raises(CotaInvalida, match="não encontrado"):
        e.definir_cota_absoluta("nao-existe", 10.0)


@pytest.mark.parametrize("cota", [math.nan, math.inf, -math.inf, None, "812,40", True])
def test_definir_cota_nao_finita(cota):
    e = torre()
    antes = [p.cota for p in e.pavimentos]
    with pytest.raises(CotaInvalida, match="cota inválida"):
        e.definir_cota_absoluta(e.pavimentos[1].id, cota)
    assert [p.cota for p in e.pavimentos] == antes


def test_definir_cota_com_pavimento_invalido_nao_muda_nada():
    e = torre()
    e.pavimentos[3].cota = math.nan
    with pytest.raises(CotaInvalida, match="Cobertura"):
        e.definir_cota_absoluta(e.pavimentos[1].id, 10.0)
    assert [p.cota for p in e.pavimentos[:3]] == [0.0, 0.0, 3.0]


def test_projeto_sem_cota_referencia_e_z_e_a_cota_do_pavimento():
    # C.9.6, DUVIDAS D-08, decisão do Eng. Rodrigo (05/11/2026): o Z global é só a cota absoluta N.O
    # definida no editor do edifício; `Projeto.cota_referencia` saiu do modelo (antes era só
    # informativa e não era somada). O referencial dessas cotas fica descrito, em texto livre, em
    # `referencial_altimetrico`.
    # Oráculo manual: Z de cada instância = cota do pavimento, sem nenhuma parcela somada.
    #   Fundação 0,00; Térreo 0,00; Tipo 1 = 3,00; Tipo 2 = 3,00 + 2,88 = 5,88; ...;
    #   Tipo 10 = 3,00 + 9 × 2,88 = 28,92; Cobertura 31,80.
    e = torre()
    projeto = _projeto(e)
    assert not hasattr(projeto, "cota_referencia")
    assert "cota_referencia" not in {f.name for f in fields(Projeto)}
    with pytest.raises(TypeError):
        Projeto(cota_referencia=812.40)
    projeto.referencial_altimetrico = "RN da prefeitura"   # texto livre, não entra no Z
    cotas = [i.cota for i in e.instancias()]
    assert cotas[:4] == pytest.approx([0.0, 0.0, 3.0, 5.88])
    assert cotas[-2:] == pytest.approx([28.92, 31.80])


def _dicionario_antigo_com_cota_referencia(valor):
    # Arquivo provisório anterior ao C.9.6: o projeto ainda trazia "cota_referencia".
    dados = para_dicionario(_projeto(torre()))
    dados["projeto"]["cota_referencia"] = valor
    return dados


def test_arquivo_antigo_com_cota_referencia_zero_abre_sem_aviso():
    avisos: list[str] = []
    reaberto = de_dicionario(_dicionario_antigo_com_cota_referencia(0.0), avisos)
    assert avisos == []
    assert not hasattr(reaberto, "cota_referencia")
    assert [p.cota for p in reaberto.edificios[0].pavimentos] == [0.0, 0.0, 3.0, 31.80]


def test_arquivo_antigo_com_cota_referencia_nao_nula_abre_com_aviso(tmp_path):
    caminho = tmp_path / "antigo.estructo.json"
    caminho.write_text(json.dumps(_dicionario_antigo_com_cota_referencia(812.40)), encoding="utf-8")
    avisos: list[str] = []
    reaberto = abrir(caminho, avisos)
    assert len(avisos) == 1
    assert "812,400 m" in avisos[0] and "descartada" in avisos[0] and "D-08" in avisos[0]
    assert not hasattr(reaberto, "cota_referencia")
    # O valor descartado não entra nas cotas (Z global = cota N.O do pavimento).
    assert [p.cota for p in reaberto.edificios[0].pavimentos] == [0.0, 0.0, 3.0, 31.80]
    # Sem a lista, abre igual (o chamador escolhe se quer os avisos).
    assert abrir(caminho) == reaberto


@pytest.mark.parametrize("valor", [None, "812,40", math.nan])
def test_cota_referencia_antiga_invalida_tambem_avisa(valor):
    avisos: list[str] = []
    de_dicionario(_dicionario_antigo_com_cota_referencia(valor), avisos)
    assert len(avisos) == 1 and "descartada" in avisos[0]


def test_gravar_nao_escreve_cota_referencia(tmp_path):
    caminho = tmp_path / "novo.estructo.json"
    salvar(_projeto(torre()), caminho)
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    assert "cota_referencia" not in dados["projeto"]
    assert "cota_referencia" not in caminho.read_text(encoding="utf-8")
    assert "referencial_altimetrico" in dados["projeto"]
