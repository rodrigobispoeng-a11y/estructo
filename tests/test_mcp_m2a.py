"""M.2a (ADR-0008): servidor MCP sem tela sobre o catálogo de comandos.

Cliente MCP em memória do SDK e uma ida e volta por stdio. Oráculos à mão:
- unidades da borda (D-163): girar 90° (anti-horário) em volta de (0; 0) leva a origem (1; 0) do sólido a (0; 1) e
  soma π/2 ao ângulo; `angulo = 30` (graus) na borda vira π/6 rad no núcleo; a viga V1 de 0,14 × 0,40 m sai como
  14 × 40 cm na leitura;
- caixa 2 × 1 × 1 m: um sólido a mais na planta Tipo depois do aceite, nenhum antes.
"""
import asyncio
import json
import math
import sys

import pytest
from mcp import StdioServerParameters
from mcp.client import Client

from estructo.aplicacao import catalogo as cat
from estructo.mcp import sessao as ss
from estructo.mcp.servidor import assinatura, criar_servidor
from estructo.modelo import Obra, Projeto, adicionar_edificio, arquivo
from estructo.modelo import comandos as cmd
from tests.test_elementos_fisicos import _modelo, _pav

CAIXA = {"largura": 2.0, "profundidade": 1.0, "altura": 1.0}


@pytest.fixture
def ctx():
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    return proj, e, _pav(e, "Tipo")


def _rodar(servidor, *chamadas):
    """Chama as ferramentas em ordem pelo cliente em memória; devolve [(json ou texto, is_error)]."""
    async def principal():
        saida = []
        async with Client(servidor) as c:
            for nome, args in chamadas:
                r = await c.call_tool(nome, args)
                texto = r.content[0].text if r.content else ""
                try:
                    saida.append((json.loads(texto), r.is_error))
                except json.JSONDecodeError:
                    saida.append((texto, r.is_error))
        return saida
    return asyncio.run(principal())


def _esquemas(servidor):
    async def principal():
        async with Client(servidor) as c:
            return {t.name: t for t in (await c.list_tools()).tools}
    return asyncio.run(principal())


def _criar(tipo, **campos):
    return ("criar_volumetria", {"pavimento_id": tipo.id, "tipo": "Caixa", "campos": {**CAIXA, **campos}})


# --- catálogo e esquema -------------------------------------------------------------------------------------------
def test_catalogo_nomes_niveis_e_assinatura():
    assert set(cat.CATALOGO) >= {"listar_edificios", "listar_pavimentos", "listar_elementos", "ler_elemento",
                                 "consistencia", "mover", "copiar", "girar", "apagar", "criar_volumetria",
                                 "alterar_volumetria", "apagar_volumetria"}
    for nome, e in cat.CATALOGO.items():
        assert e.nome == nome and e.nivel in (cat.LEITURA, cat.MODELAGEM, cat.PROCESSAMENTO, cat.EMISSAO, cat.PONTE, cat.BIBLIOTECA) and e.descricao
        params = assinatura(e).parameters
        assert "projeto" not in params and "edificio" not in params
        if e.nivel == cat.MODELAGEM:
            assert "edificio_id" in params
    with pytest.raises(ValueError, match="repetido"):
        cat.registrar("mover", cat.MODELAGEM, "x")(lambda edificio: None)


def test_esquema_com_unidades_e_anotacoes(ctx):
    proj, _e, _tipo = ctx
    t = _esquemas(criar_servidor(ss.Sessao(proj)))
    mover = t["mover"].input_schema
    assert mover["required"] == ["ids", "dx", "dy"]
    assert mover["properties"]["dx"]["description"] == "unidade: m"
    assert t["girar"].input_schema["properties"]["angulo"]["description"] == "unidade: graus"
    assert "angulo em graus" in t["criar_volumetria"].input_schema["properties"]["campos"]["description"]
    assert t["listar_pavimentos"].annotations.read_only_hint is True
    assert t["apagar"].annotations.read_only_hint is False and "salvar_como" not in t


def test_recurso_do_catalogo(ctx):
    proj, _e, _tipo = ctx

    async def principal():
        async with Client(criar_servidor(ss.Sessao(proj))) as c:
            return await c.read_resource("estructo://catalogo")
    dados = json.loads(asyncio.run(principal()).contents[0].text)
    assert {"nome": "mover", "nivel": "Modelagem", "descricao": cat.CATALOGO["mover"].descricao,
            "unidades": {"dx": "m", "dy": "m"}, "desfaz": True} in dados


# --- leitura e unidades da borda ----------------------------------------------------------------------------------
def test_leitura_em_unidades_da_borda(ctx):
    proj, e, tipo = ctx
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    (pavs, err1), (viga, err2), (elems, err3) = _rodar(
        criar_servidor(ss.Sessao(proj, nivel=ss.NIVEL_LEITURA)),
        ("listar_pavimentos", {}), ("ler_elemento", {"id": v1.id}),
        ("listar_elementos", {"pavimento_id": tipo.id}))
    assert not (err1 or err2 or err3)
    assert [p["nome"] for p in pavs["itens"]] == [p.nome for p in sorted(e.pavimentos, key=lambda p: p.cota)]
    assert (viga["b"], viga["h"], viga["pontos"]) == (pytest.approx(14.0), pytest.approx(40.0), [[0.0, 0.0], [6.0, 0.0]])
    assert {x["nome"] for x in elems["itens"]} >= {"P1", "P2", "V1", "V2", "L1", "A1"}


def test_planta_inexistente_volta_como_erro_da_ferramenta(ctx):
    proj, _e, _tipo = ctx
    (msg, erro), = _rodar(criar_servidor(ss.Sessao(proj)), ("listar_elementos", {"pavimento_id": "nada"}))
    assert erro and "planta nada não existe" in msg


# --- níveis -------------------------------------------------------------------------------------------------------
def test_nivel_leitura_recusa_modelagem(ctx):
    proj, _e, tipo = ctx
    sessao = ss.Sessao(proj, nivel=ss.NIVEL_LEITURA, cliente="teste")
    (msg, erro), = _rodar(criar_servidor(sessao), _criar(tipo))
    assert erro and "nível Leitura" in msg
    assert tipo.volumetria == [] and proj.revisao == 0
    assert proj.registro_ia[-1]["resultado"] == ss.NEGADA_NIVEL and proj.registro_ia[-1]["cliente"] == "teste"


def test_proposta_nao_muda_o_modelo_e_aceite_executa_com_rotulo(ctx):
    proj, _e, tipo = ctx
    sessao = ss.Sessao(proj, cliente="Claude")
    (r, erro), (lista, _) = _rodar(criar_servidor(sessao), _criar(tipo, angulo=30.0), ("listar_propostas", {}))
    assert not erro and r["resultado"] == ss.PROPOSTA and r["descricao"] == "IA: Criar VOL1"
    assert tipo.volumetria == [] and proj.revisao == 0                     # nada aplicado
    assert [p["proposta"] for p in lista["itens"]] == [r["proposta"]]
    dif = sessao.aceitar(r["proposta"])
    assert len(tipo.volumetria) == 1 and tipo.volumetria[0].angulo == pytest.approx(math.pi / 6)
    h = sessao.historico
    assert h.desfazer_pilha[-1] is dif and dif.descricao == "IA: Criar VOL1"
    assert h.origem(dif) == "IA: Claude" and h.chaves_desfazer[-1] == (_e.id, tipo.id)   # chave da tela (J.22)
    assert [x["resultado"] for x in proj.registro_ia] == [ss.PROPOSTA, ss.ACEITA]
    assert proj.registro_ia[0]["parametros"]["campos"]["angulo"] == 30.0          # registro na unidade da borda
    h.desfazer()
    assert tipo.volumetria == [] and sessao.propostas == {}


def test_recusa_do_engenheiro(ctx):
    proj, _e, tipo = ctx
    sessao = ss.Sessao(proj)
    (r, _), = _rodar(criar_servidor(sessao), _criar(tipo))
    sessao.recusar(r["proposta"])
    assert tipo.volumetria == [] and sessao.propostas == {}
    assert proj.registro_ia[-1]["resultado"] == ss.RECUSADA_USUARIO
    with pytest.raises(cmd.ComandoRecusado, match="não existe"):
        sessao.aceitar(r["proposta"])


def test_proposta_obsoleta(ctx):
    """D-162: o engenheiro mexeu no modelo depois do pedido; o aceite é recusado e nada da proposta entra."""
    proj, e, tipo = ctx
    sessao = ss.Sessao(proj)
    (r, _), = _rodar(criar_servidor(sessao), _criar(tipo))
    p1 = next(p for p in e.pilares if p.nome == "P1")
    sessao.historico.executar(cmd.alterar(e, p1.id, nome="P1A"))           # ação do usuário
    with pytest.raises(cmd.ComandoRecusado, match="obsoleta"):
        sessao.aceitar(r["proposta"])
    assert tipo.volumetria == [] and sessao.propostas == {}
    assert proj.registro_ia[-1]["resultado"] == ss.OBSOLETA


def test_recusa_da_validacao_sem_mudar_nada(ctx):
    proj, _e, tipo = ctx
    for nivel in (ss.NIVEL_PROPOSTA, ss.NIVEL_EXECUCAO):
        sessao = ss.Sessao(proj, nivel=nivel)
        (r, erro), = _rodar(criar_servidor(sessao), _criar(tipo, largura=-1.0))
        assert not erro and r == {"resultado": ss.RECUSADA_VALIDACAO, "motivo": "largura deve ser positivo."}
        assert tipo.volumetria == [] and sessao.propostas == {} and proj.revisao == 0
        assert proj.registro_ia[-1]["resultado"] == ss.RECUSADA_VALIDACAO


def test_recusa_do_historico_na_conferencia_e_na_execucao(ctx):
    """O planejador aceita mover a abertura A1 20 m, mas a validação do projeto recusa (a abertura sai da laje, como
    em test_comandos_dominio): na Proposta a conferência numa cópia já recusa; na Execução o `Historico` reverte."""
    proj, _e, tipo = ctx
    a1 = tipo.aberturas[0]
    antes = list(a1.contorno)
    for nivel in (ss.NIVEL_PROPOSTA, ss.NIVEL_EXECUCAO):
        sessao = ss.Sessao(proj, nivel=nivel)
        (r, erro), = _rodar(criar_servidor(sessao), ("mover", {"ids": [a1.id], "dx": 20.0, "dy": 0.0}))
        assert not erro and r["resultado"] == ss.RECUSADA_VALIDACAO and "A1" in r["motivo"]
        assert tipo.aberturas[0].contorno == antes and sessao.propostas == {} and proj.revisao == 0
    (r, erro), = _rodar(criar_servidor(ss.Sessao(proj)), ("mover", {"ids": [a1.id], "dx": 0.1, "dy": 0.0}))
    assert r["resultado"] == ss.PROPOSTA and tipo.aberturas[0].contorno == antes     # a cópia não vaza


def test_execucao_desfazer_da_ia_e_girar_em_graus(ctx):
    proj, _e, tipo = ctx
    sessao = ss.Sessao(proj, nivel=ss.NIVEL_EXECUCAO, cliente="Claude")
    (r, erro), = _rodar(criar_servidor(sessao), _criar(tipo, origem=[1.0, 0.0]))
    assert not erro and r["resultado"] == ss.EXECUTADA and len(tipo.volumetria) == 1
    vid = tipo.volumetria[0].id
    (g, erro), = _rodar(criar_servidor(sessao), ("girar", {"ids": [vid], "cx": 0.0, "cy": 0.0, "angulo": 90.0}))
    assert not erro and g["resultado"] == ss.EXECUTADA
    obj = tipo.volumetria[0]
    assert obj.origem == pytest.approx((0.0, 1.0), abs=1e-12) and obj.angulo == pytest.approx(math.pi / 2)
    (d, erro), = _rodar(criar_servidor(sessao), ("desfazer", {}))
    assert not erro and d["resultado"] == "desfeita"
    assert tipo.volumetria[0].origem == pytest.approx((1.0, 0.0))
    # ação do engenheiro no topo: a IA não desfaz
    sessao.historico.executar(cmd.alterar(_e, vid, nome="VOLX"))
    (msg, erro), = _rodar(criar_servidor(sessao), ("desfazer", {}))
    assert erro and "engenheiro" in msg and tipo.volumetria[0].nome == "VOLX"


def test_desfazer_so_em_execucao(ctx):
    proj, _e, _tipo = ctx
    (msg, erro), = _rodar(criar_servidor(ss.Sessao(proj)), ("desfazer", {}))
    assert erro and "Execução" in msg


def test_executor_da_tela_recebe_chave_e_origem(ctx):
    """M.2b troca o executor pelo QUndoStack; aqui um executor de teste confere o que chega."""
    proj, _e, tipo = ctx
    recebidos = []
    h = cmd.Historico(proj)
    sessao = ss.Sessao(proj, nivel=ss.NIVEL_EXECUCAO, historico=h, cliente="X",
                       executor=lambda dif, chave, origem: recebidos.append((dif.descricao, chave, origem))
                       or h.executar(dif, chave, origem=origem))
    _rodar(criar_servidor(sessao), _criar(tipo))
    assert recebidos == [("IA: Criar VOL1", (_e.id, tipo.id), "IA: X")]


# --- registro da IA no arquivo ------------------------------------------------------------------------------------
def test_registro_da_ia_vai_no_arquivo(ctx, tmp_path):
    proj, _e, tipo = ctx
    sessao = ss.Sessao(proj, nivel=ss.NIVEL_EXECUCAO, cliente="Claude",
                       relogio=lambda: __import__("datetime").datetime(2026, 11, 12, 15, 30))
    _rodar(criar_servidor(sessao), _criar(tipo))
    caminho = arquivo.salvar(proj, tmp_path / "p.estr")
    linha = arquivo.abrir(caminho).registro_ia[0]
    assert linha == {"data": "2026-11-12T15:30:00", "cliente": "Claude", "nivel": "Execução",
                     "ferramenta": "criar_volumetria",
                     "parametros": {"pavimento_id": tipo.id, "tipo": "Caixa", "campos": CAIXA},
                     "resultado": ss.EXECUTADA, "ids": proj.registro_ia[0]["ids"], "revisao": 1}


def test_salvar_como_nunca_sobrescreve(ctx, tmp_path):
    proj, _e, _tipo = ctx
    existente = tmp_path / "a.estr"
    existente.write_bytes(b"x")
    srv = criar_servidor(ss.Sessao(proj, nivel=ss.NIVEL_EXECUCAO), permitir_salvar_como=True)
    r = _rodar(srv, ("salvar_como", {"caminho": str(existente)}), ("salvar_como", {"caminho": str(tmp_path / "b.txt")}),
               ("salvar_como", {"caminho": str(tmp_path / "c.estr")}))
    assert r[0][1] and "já existe" in r[0][0] and existente.read_bytes() == b"x"
    assert r[1][1] and ".estr" in r[1][0]
    assert not r[2][1] and arquivo.abrir(tmp_path / "c.estr").id == proj.id
    (msg, erro), = _rodar(criar_servidor(ss.Sessao(proj), permitir_salvar_como=True),
                          ("salvar_como", {"caminho": str(tmp_path / "d.estr")}))
    assert erro and "Execução" in msg and not (tmp_path / "d.estr").exists()


# --- ida e volta por stdio ----------------------------------------------------------------------------------------
def test_ida_e_volta_por_stdio(ctx, tmp_path):
    proj, _e, tipo = ctx
    origem = arquivo.salvar(proj, tmp_path / "obra.estr")
    copia = tmp_path / "obra-ia.estr"
    params = StdioServerParameters(command=sys.executable,
                                   args=["-m", "estructo.mcp", "--projeto", str(origem), "--nivel", "Execução",
                                         "--cliente", "stdio"],
                                   cwd=str(__import__("pathlib").Path(__file__).resolve().parents[1]))

    async def principal():
        async with Client(params) as c:
            pavs = await c.call_tool("listar_pavimentos", {})
            cria = await c.call_tool(*_criar(tipo))
            grava = await c.call_tool("salvar_como", {"caminho": str(copia)})
            return pavs, cria, grava
    pavs, cria, grava = asyncio.run(principal())
    assert not (pavs.is_error or cria.is_error or grava.is_error)
    assert len(json.loads(pavs.content[0].text)["itens"]) == len(proj.edificios[0].pavimentos)
    nova = arquivo.abrir(copia)
    assert [v.nome for v in _pav(nova.edificios[0], "Tipo").volumetria] == ["VOL1"]
    assert [x["resultado"] for x in nova.registro_ia] == [ss.EXECUTADA, "gravado"]
    assert arquivo.abrir(origem).registro_ia == []                             # o aberto não é gravado


# --- cada ferramenta de modelagem (ADR-0008, 7) --------------------------------------------------------------------
def _parametros(nome, e, tipo, vol):
    """Um pedido válido de cada ferramenta de Modelagem, sobre o sólido `vol` da planta Tipo."""
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    return {"mover": {"ids": [vol.id], "dx": 1.0, "dy": 0.5},
            "copiar": {"ids": [vol.id], "dx": 3.0, "dy": 0.0},
            "girar": {"ids": [vol.id], "cx": 0.0, "cy": 0.0, "angulo": 45.0},
            "apagar": {"ids": [vol.id]},
            "criar_volumetria": {"pavimento_id": tipo.id, "tipo": "Caixa", "campos": dict(CAIXA)},
            "alterar_volumetria": {"id": vol.id, "campos": {"angulo": 45.0}},
            "apagar_volumetria": {"ids": [vol.id]},
            "criar_pilar": {"x": 10.0, "y": 5.0, "b": 25.0, "h": 50.0},
            "criar_viga": {"pavimento_id": tipo.id, "pontos": [[20.0, 0.0], [25.0, 0.0]]},
            "criar_laje": {"pavimento_id": tipo.id, "contorno": [[0.0, 0.0], [6.0, 0.0], [6.0, -3.0]]},   # sob a V1
            "criar_eixo": {"inicio": [0.0, -2.0], "fim": [10.0, -2.0]},
            "criar_abertura": {"pavimento_id": tipo.id, "contorno": [[1.0, 4.0], [2.0, 4.0], [2.0, 5.0]]},  # na L1
            "alterar_laje": {"id": tipo.lajes[0].id, "rebaixo": 0.05},
            "criar_furo_viga": {"viga_id": next(v.id for v in tipo.vigas if v.nome == "V1"), "posicao": 3.0,
                                "distancia": 10.0},
            "aplicar_carga": {"id": tipo.lajes[0].id, "valor": 0.2},
            "criar_cobertura": {"pavimento_id": tipo.id, "canto1": [0.5, 0.5], "canto2": [2.5, 3.5], "composicao": "CER"},
            "criar_reservatorio": {"pavimento_id": tipo.id, "centro": [2.5, 3.0]},
            "criar_muro": {"pavimento_id": tipo.id, "pontos": [[20.0, 0.0], [26.0, 0.0]]},
            "criar_cortina": {"pavimento_id": tipo.id, "pontos": [[30.0, 0.0], [36.0, 0.0]]},
            "criar_escada": {"pavimento_id": tipo.id, "pe": [10.0, 0.0], "topo": [10.0, 4.0]},
            "criar_rampa": {"pavimento_id": tipo.id, "contorno": [[40.0, 0.0], [40.0, 1.2], [44.0, 1.2], [44.0, 0.0]]},
            "criar_carga_pontual": {"pavimento_id": tipo.id, "ponto": [2.5, 3.0], "permanente": [0, 0, 1.0, 0, 0]},
            "espelhar": {"ids": [vol.id], "a": [0.0, 10.0], "b": [1.0, 10.0]},
            "matriz": {"ids": [vol.id], "dx": 3.0, "nx": 2},
            "matriz_polar": {"ids": [vol.id], "cx": 0.0, "cy": 0.0, "n_itens": 4, "angulo_entre": 90.0},
            "dividir_viga": {"id": next(v.id for v in tipo.vigas if v.nome == "V1"), "posicao": 1.5},
            "dividir_pecas": {"ids": [v1.id], "partes": 3},
            "ajustar_ponta": {"ids": [v1.id], "x1": v1.pontos[-1][0] + 0.5, "y1": -1.0, "x2": v1.pontos[-1][0] + 0.5,
                              "y2": 1.0},
            "cortar_pecas": {"ids": [v1.id], "contorno": [[1.0, -1.0], [2.0, -1.0], [2.0, 1.0], [1.0, 1.0]]},
            "inserir_parametrico": {"pavimento_id": tipo.id, "definicao": MESA, "ponto": [20.0, 5.0]},
            "pedido_composto": {"acoes": [
                {"ferramenta": "criar_volumetria", "parametros": {"pavimento_id": tipo.id, "tipo": "Caixa",
                                                                  "campos": dict(CAIXA)}},
                {"ferramenta": "mover", "parametros": {"ids": [vol.id], "dx": 1.0, "dy": 0.0}}]}}[nome]


# Mesa de `tests/test_parametricos_n4.py`: tampo e 4 pernas (5 sólidos)
MESA = {"nome": "Mesa", "parametros": [{"nome": "L", "valor": 1.2, "minimo": 0.3}, {"nome": "B", "valor": 0.8},
                                       {"nome": "H", "valor": 0.75}, {"nome": "e", "valor": 0.04},
                                       {"nome": "p", "valor": 0.05}],
        "partes": [{"nome": "Tampo", "forma": "Caixa",
                    "dimensoes": {"largura": "L", "profundidade": "B", "altura": "e"}, "posicao": ["0", "0", "H - e"]},
                   {"nome": "Perna", "forma": "Caixa", "dimensoes": {"largura": "p", "profundidade": "p",
                                                                     "altura": "H - e"},
                    "posicao": ["-(L - p)/2", "-(B - p)/2", "0"], "replicar": ["2", "L - p", "0", "0"],
                    "replicar2": ["2", "0", "B - p", "0"]}]}
# testadas à parte em tests/test_mcp_m2c.py: o retrato da planta não muda com o grupo, e a união pede duas vigas
# que se encontram pela ponta (o modelo daqui não tem)
# detalhar_elementos e refazer_detalhe: em test_mcp_m4a e test_mcp_m4c; fundações (na Fundação): m2k e m2m
FORA_DO_PARAMETRIZADO = {"combinar_volumetria", "separar_volumetria",      # N.5: em test_volumetria_booleanas
                         "desagrupar_volumetria", "unir_vigas", "detalhar_elementos", "refazer_detalhe",
                         "posicionar_perfis", "encostar_perfis",     # idem, em test_posicao_perfis_met32
                         "numerar_pecas", "trocar_marca", "escolher_peca_principal",      # pedem peças de aço: em test_marcas_fixas_as2
                         "estender_perfis", "recortar_no_encontro", "recortar_a_ponta", "abrir_na_alma", "cortar_no_plano", "dividir_na_peca",
                         "enrijecer_no_plano", "copiar_pecas_de_aco", "copiar_com_ajuste",
                         "espelhar_pecas_de_aco", "girar_pecas_de_aco",                    # idem, em test_ajuste_de_pecas_met34 e test_recorte_na_ponta_met42
                         "dividir_chapas", "juntar_chapas", "dobrar_chapa", "criar_aba_na_chapa", "desdobrar_chapas",
                         "chanfrar_cantos_da_chapa", "chanfrar_lados_da_chapa", "alongar_furos_da_chapa",
                              "criar_furos_e_parafusos", "mudar_distribuicao_dos_furos", "furar_chapa", "tirar_furos_da_chapa", "escarear_furos_da_chapa", "ampliar_chapas",      # idem, em test_trabalho_em_chapas_as7
                         "recortar_chapa", "recortar_chapa_em_volta", "levar_chapa_ao_encontro",      # idem, em test_recorte_de_chapas_met42b
                         "unir_pecas", "copiar_para_pavimentos",     # IU.TM2: em test_edicao_especial_iu_tm2
                         "definir_lote_fase", "salvar_busca_de_aco", "apagar_busca_de_aco",      # idem, em test_listas_lotes_aco_as8
                         "agrupar_perfis", "desagrupar_perfis",      # idem, em test_grupos_de_perfis_met21h
                         "atribuir_regiao_de_montagem",  # pede edifício pré-moldado com regiões: em test_etapas_montagem_tela_pre9b
                         "trocar_perfis",                # pede peças de aço: em test_troca_perfis_met21b
                         "contraflecha_das_vigas",       # idem, em test_contraflecha_e_escora_as9l
                         "alterar_rampa",                # pede uma rampa na planta: em test_rampa_comando_vi10e7
                         "manter_armadura_tqs",          # T.9: precisa de armadura do TQS (test_tqs_emissao_t9)
                         "otimizar_textos_lajes",        # PG.34: em test_lajes_textos_rapidos_pg34
                         "criar_sapata", "criar_bloco", "criar_tubulao", "criar_sapata_corrida", "criar_viga_alavanca",
                         "redefinir_detalhes",   # o último em test_mcp_m2d2 (pede a biblioteca do escritório)
                         # G.18 (05/12/2026): os títulos replicados, em test_titulos_planta_g18 (o retrato da planta
                         # não lista os desenhos)
                         "criar_titulo_em_todos", "criar_titulo_automatico", "apagar_titulo_em_todos",
                         "desvincular_titulo",
                         "cotar_automaticamente"}       # G.17: em test_cotagem_automatica_g17


DO_EDIFICIO = {"criar_pilar", "criar_eixo"}       # sem chave de pavimento: ação do edifício (pilares e eixos)


MODELAGEM = sorted(n for n, x in cat.CATALOGO.items() if x.nivel == cat.MODELAGEM)
PARAMETRIZADO = [n for n in MODELAGEM if n not in FORA_DO_PARAMETRIZADO]


def test_todas_as_ferramentas_de_modelagem_tem_caso():
    assert set(MODELAGEM) == {"mover", "copiar", "girar", "apagar", "criar_volumetria", "alterar_volumetria",
                              "apagar_volumetria", "criar_pilar", "criar_viga", "criar_laje", "criar_eixo",
                              "espelhar", "matriz", "matriz_polar", "dividir_viga", "unir_vigas", "trocar_perfis", "agrupar_perfis",
                              "contraflecha_das_vigas",
                              "desagrupar_perfis", "atribuir_regiao_de_montagem",
                              "desagrupar_perfis", "posicionar_perfis", "encostar_perfis",
                              "numerar_pecas", "trocar_marca", "escolher_peca_principal",
                              "estender_perfis", "recortar_no_encontro", "recortar_a_ponta", "abrir_na_alma", "cortar_no_plano", "dividir_na_peca",
                         "enrijecer_no_plano", "copiar_pecas_de_aco", "copiar_com_ajuste",
                              "espelhar_pecas_de_aco", "girar_pecas_de_aco",
                              "dividir_chapas", "juntar_chapas", "dobrar_chapa", "criar_aba_na_chapa", "desdobrar_chapas",
                              "chanfrar_cantos_da_chapa", "chanfrar_lados_da_chapa", "alongar_furos_da_chapa",
                              "criar_furos_e_parafusos", "mudar_distribuicao_dos_furos", "furar_chapa", "tirar_furos_da_chapa", "escarear_furos_da_chapa", "ampliar_chapas",
                              "recortar_chapa", "recortar_chapa_em_volta", "levar_chapa_ao_encontro",
                              "dividir_pecas", "unir_pecas", "ajustar_ponta", "cortar_pecas", "copiar_para_pavimentos",
                              "definir_lote_fase", "salvar_busca_de_aco", "apagar_busca_de_aco",
                              "desagrupar_volumetria", "combinar_volumetria", "separar_volumetria",
                              "inserir_parametrico", "pedido_composto",
                              "detalhar_elementos", "criar_abertura", "alterar_laje", "refazer_detalhe",
                              "criar_furo_viga", "aplicar_carga", "criar_carga_pontual", "criar_rampa",
                              "alterar_rampa",
                              "criar_cobertura", "criar_reservatorio", "criar_sapata", "criar_bloco", "criar_tubulao",
                              "criar_muro", "criar_escada", "criar_sapata_corrida", "criar_viga_alavanca",
                              "criar_cortina", "redefinir_detalhes", "manter_armadura_tqs", "otimizar_textos_lajes",
                              "criar_titulo_em_todos", "criar_titulo_automatico", "apagar_titulo_em_todos",
                              "desvincular_titulo",
                         "cotar_automaticamente"}       # G.17: em test_cotagem_automatica_g17


@pytest.fixture
def com_solido(ctx):
    proj, e, tipo = ctx
    h = cmd.Historico(proj)
    from estructo.modelo import volumetria as vol
    h.executar(vol.criar_volumetria(e, tipo.id, "Caixa", origem=(1.0, 0.0), **CAIXA))     # ação do usuário
    return proj, e, tipo, tipo.volumetria[0], h


def _retrato(proj, tipo):
    eixos = [(x.nome, x.pontos) for x in proj.edificios[0].eixos]
    return json.dumps([cat.listar_elementos(proj, tipo.id), eixos], sort_keys=True)


@pytest.mark.parametrize("nome", PARAMETRIZADO)
def test_ferramenta_niveis_proposta_aceite_desfazer(com_solido, nome):
    proj, e, tipo, vol, h = com_solido
    params = _parametros(nome, e, tipo, vol)
    antes, rev = _retrato(proj, tipo), proj.revisao
    # Leitura: recusa e não mexe
    (msg, erro), = _rodar(criar_servidor(ss.Sessao(proj, nivel=ss.NIVEL_LEITURA, historico=h)), (nome, params))
    assert erro and "nível Leitura" in msg and _retrato(proj, tipo) == antes
    # Proposta: nada muda até o aceite
    sessao = ss.Sessao(proj, historico=h, cliente="Claude")
    (r, erro), = _rodar(criar_servidor(sessao), (nome, params))
    assert not erro and r["resultado"] == ss.PROPOSTA and _retrato(proj, tipo) == antes and proj.revisao == rev
    dif = sessao.aceitar(r["proposta"])
    assert _retrato(proj, tipo) != antes and proj.revisao == rev + 1
    assert dif.descricao.startswith("IA: ") and h.origem(dif) == "IA: Claude" and h.desfazer_pilha[-1] is dif
    assert h.chaves_desfazer[-1] == (None if nome in DO_EDIFICIO else (e.id, tipo.id))   # o resto na planta Tipo
    h.desfazer()
    assert _retrato(proj, tipo) == antes
    # obsoleta: o engenheiro refaz e a proposta nova planejada antes perde a vez
    (r, _), = _rodar(criar_servidor(sessao), (nome, params))
    h.refazer()
    with pytest.raises(cmd.ComandoRecusado, match="obsoleta"):
        sessao.aceitar(r["proposta"])


def test_alterar_volumetria_em_graus(com_solido):
    """45° na borda = π/4 rad no núcleo; o ângulo de revolução também (270° = 3π/2)."""
    proj, e, tipo, vol, h = com_solido
    sessao = ss.Sessao(proj, nivel=ss.NIVEL_EXECUCAO, historico=h)
    _rodar(criar_servidor(sessao), ("alterar_volumetria", {"id": vol.id, "campos": {"angulo": 45.0}}),
           ("criar_volumetria", {"pavimento_id": tipo.id, "tipo": "Revolução",
                                 "campos": {"perfil": [[1.0, 0.0], [2.0, 0.0], [2.0, 1.0], [1.0, 1.0]],
                                            "angulo_revolucao": 270.0}}))
    assert tipo.volumetria[0].angulo == pytest.approx(math.pi / 4)
    assert tipo.volumetria[1].angulo_revolucao == pytest.approx(3 * math.pi / 2)
    (lido, _), = _rodar(criar_servidor(sessao), ("ler_elemento", {"id": vol.id}))
    assert lido["angulo"] == pytest.approx(45.0)


def test_leituras_restantes(ctx):
    """listar_edificios e consistencia; ângulo do pilar em graus na leitura (30° girado à mão)."""
    proj, e, _tipo = ctx
    p1 = next(p for p in e.pilares if p.nome == "P1")
    p1.angulo = math.pi / 6
    (eds, err1), (cons, err2), (pil, err3) = _rodar(criar_servidor(ss.Sessao(proj, nivel=ss.NIVEL_LEITURA)),
                                                    ("listar_edificios", {}), ("consistencia", {}),
                                                    ("ler_elemento", {"id": p1.id}))
    assert not (err1 or err2 or err3)
    assert eds["itens"] == [{"id": e.id, "nome": e.nome, "pavimentos": len(e.pavimentos)}]
    from estructo.modelo import validar
    assert len(cons["itens"]) == len(validar(proj))
    assert pil["angulo"] == pytest.approx(30.0) and pil["tipo"] == "Pilar"


def test_diferenca_vazia_sem_mudanca(ctx):
    proj, _e, _tipo = ctx
    sessao = ss.Sessao(proj, nivel=ss.NIVEL_EXECUCAO)
    (r, erro), = _rodar(criar_servidor(sessao), ("girar", {"ids": [], "cx": 0.0, "cy": 0.0, "angulo": 10.0}))
    assert not erro and r["resultado"] == ss.SEM_MUDANCA and proj.revisao == 0
    assert proj.registro_ia[-1]["resultado"] == ss.SEM_MUDANCA and sessao.historico.desfazer_pilha == []


# --- M.2b2: prévia fantasma da proposta (sem Qt) --------------------------------------------------------------------
def test_previa_da_proposta_caixa(ctx):
    """Caixa 2 × 1 × 1 centrada em (1; 0) na planta Tipo: silhueta x de 0 a 2, y de −0,5 a 0,5; prisma da cota da
    planta até 1 m acima (à mão). O modelo aberto não muda."""
    proj, _e, tipo = ctx
    sessao = ss.Sessao(proj)
    (r, _), = _rodar(criar_servidor(sessao), _criar(tipo, origem=[1.0, 0.0]))
    previa = sessao.previa(r["proposta"])
    assert tipo.volumetria == [] and proj.revisao == 0
    (contorno,), = [previa.contornos_do_pavimento(tipo.id)]
    xs, ys = [p[0] for p in contorno], [p[1] for p in contorno]
    assert (min(xs), max(xs), min(ys), max(ys)) == pytest.approx((0.0, 2.0, -0.5, 0.5))
    prisma, = previa.prismas
    assert (prisma.z0, prisma.z1) == pytest.approx((tipo.cota, tipo.cota + 1.0))
    assert set(previa.contornos) == {tipo.id} and previa.apagados == frozenset()


def test_previa_de_mover_e_apagar(com_solido):
    """Mover o sólido 1 m em x: a silhueta nova vai de 1 a 3 (era 0 a 2); apagar: o contorno vai para os apagados."""
    proj, _e, tipo, vol, h = com_solido
    sessao = ss.Sessao(proj, historico=h)
    (m, _), (a, _) = _rodar(criar_servidor(sessao), ("mover", {"ids": [vol.id], "dx": 1.0, "dy": 0.0}),
                            ("apagar", {"ids": [vol.id]}))
    (c,), = [sessao.previa(m["proposta"]).contornos_do_pavimento(tipo.id)]
    assert (min(p[0] for p in c), max(p[0] for p in c)) == pytest.approx((1.0, 3.0))
    assert vol.origem == (1.0, 0.0)
    pa = sessao.previa(a["proposta"])
    assert pa.apagados == {vol.id} and pa.contornos == {} and len(pa.contornos_apagados[tipo.id]) == 1


def test_previa_de_proposta_obsoleta_recusada(com_solido):
    """Revisor M.2b2: a IA propõe apagar o sólido, o engenheiro apaga à mão; a prévia é recusada sem erro solto e o
    modelo não muda. A diferença que não cabe no modelo também vira recusa (não StopIteration)."""
    from estructo.mcp.previa import previa_da_diferenca
    proj, e, tipo, vol, h = com_solido
    sessao = ss.Sessao(proj, historico=h)
    (a, _), = _rodar(criar_servidor(sessao), ("apagar", {"ids": [vol.id]}))
    dif = sessao.propostas[a["proposta"]].diferenca
    h.executar(cmd.apagar(e, [vol.id]))                                   # ação do usuário
    with pytest.raises(cmd.ComandoRecusado, match="obsoleta"):
        sessao.previa(a["proposta"])
    with pytest.raises(cmd.ComandoRecusado, match="não se aplica"):
        previa_da_diferenca(proj, dif)
    assert tipo.volumetria == []
