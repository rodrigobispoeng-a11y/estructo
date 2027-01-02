"""Propriedades de pilar e viga no painel Propriedades (D.2K, MOD-02, MOD-10, MOD-11).

Só a descrição declarativa e o adaptador: o inspector genérico monta os campos. A seção do pilar
é a da planta de trabalho (barra superior) e o escopo da alteração escolhe entre todas as plantas
com a mesma seção ou só a atual, como no TQS. Nenhum cálculo aqui.
"""
from __future__ import annotations

import copy
import dataclasses
import functools
import math
from collections import Counter
from dataclasses import fields
from typing import Any

from estructo.modelo import Edificio, Pavimento
from estructo.desenho import padroes_hachura as _ph
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import elementos as el
from estructo.modelo import flambagem as fl
from estructo.modelo import muros as muros_mod
from estructo.modelo import cortinas as cortinas_mod
from estructo.modelo.conjuntos_metalicos import pilares_da_fundacao
from estructo.modelo.consolos import LADOS as _LADOS_CONSOLO
from estructo.modelo.pre_moldado import e_misto
from estructo.modelo.titulos import PadraoTitulo, padrao_do_tipo, proximo_titulo
from estructo.propriedades import CALCULADO, ESCOLHA, NUMERO, TEXTO, DescricaoObjeto, Propriedade
from estructo.unidades import formatar_grandeza, formatar_numero
from estructo_ui.textos_tela import curto

AJUDA_DESNIVEL = ("Desnível do topo em relação ao nível do pavimento. <b>Positivo</b>: o topo fica "
                  "<b>abaixo</b> do nível (a planta indica −XX cm). <b>Negativo</b>: o topo fica "
                  "<b>acima</b> do nível (a planta indica +XX cm).")
# botões ao lado do nome (pedido de 07/11/2026): (ação, ícone, dica)
BOTOES_TITULO = (("proximo_titulo", "proximo_titulo", "Próximo título disponível (não usado)"),
                 ("padrao_titulo", "padrao_titulo", "Padrão de títulos: prefixo, sufixo e nota"))
SIM_NAO = (("Sim", True), ("Não", False))
# AB.5b (06/12/2026): textos curtos que cabem no painel em 1366 px (o texto inteiro fica na dica da lista)
ESCOPOS = ((curto("Todas as plantas com a mesma seção"), "todas"), ("Só a planta atual", "atual"))


def _opcoes(lista: tuple[str, ...]) -> tuple[tuple[str, str], ...]:
    return tuple((x, x) for x in lista)


def _plantas(edificio: Edificio) -> tuple[tuple[str, str], ...]:
    return tuple((p.nome or "(sem nome)", p.id) for p in sorted(edificio.pavimentos, key=lambda p: -p.cota))


AJUDA_PERFIL = ("Perfil de aço do catálogo, com a altura no y local do pilar e a alma da viga em pé. Trocar a série e aplicar "
                "refaz a lista, com o perfil de altura mais próxima. <b>Concreto</b>: a barra volta à seção b × h.")


# campos da viga e do pilar que não dizem nada numa barra de aço
SO_DO_CONCRETO = ("b", "h", "forma", "mesa", "mesa_largura", "viga_faixa", "retracao", "protensao", "cobrimento", "ambiente",
                  "adaptacao_plastica", "simula_cortina", "acao_local", "acao_local_inversao", "fck", "pilar_parede",
                  "nao_linearidade", "puncao_obrigatoria", "estaca_broca", "revestimento", "altura_fundacao", "flambagem_x", "flambagem_y")


def _propriedades_do_perfil(edificio, objetos, em_barra: bool = False) -> tuple:
    """MET.20b: a série e o perfil, no edifício metálico ou na barra que já tem perfil. `em_barra`: com as séries que não vão em viga nem
    em pilar."""
    from estructo.modelo import barras_de_aco as ba
    from estructo.modelo.pre_moldado import e_metalico
    nomes = [n for o in objetos if isinstance(n := o.get("perfil"), str)]
    if not (edificio is not None and e_metalico(edificio)) and not any(nomes):
        return ()
    familias = [f for f in ba.FAMILIAS if any(ba.familia_de(n) == f for n in nomes)] or [ba.FAMILIAS[0]]
    return (Propriedade("perfil_familia", "Série", "Seção", ESCOLHA, ajuda=AJUDA_PERFIL,
                        opcoes=(("Concreto (b × h)", ba.CONCRETO), *((f, f) for f in ba.familias(*familias, de_barra=em_barra)))),
            Propriedade("perfil", "Perfil", "Seção", ESCOLHA, ajuda=AJUDA_PERFIL,
                        opcoes=tuple((n, n) for f in familias for n in (dict.fromkeys(x for x in nomes if ba.familia_de(x) == f) if f in ba.COM_MEDIDAS
                                                                        else ba.da_familia(f, *(x for x in nomes if ba.familia_de(x) == f))))),
            *(_medidas_do_perfil() if nomes and all(ba.familia_de(n) in ba.COM_MEDIDAS for n in nomes) else ()),
            Propriedade("grupo_perfil", "Grupo", "Seção", CALCULADO, calcular=lambda o: _texto_do_grupo(edificio, o)))


def _contraflecha() -> Propriedade:
    """AS.9l: só na viga de aço e na barra que trabalha como viga."""
    return Propriedade("contraflecha", "Contraflecha", "Seção", NUMERO, grandeza="dimensao_secao", minimo=0.0, casas=1,
                       ajuda="De fábrica, para cima no meio do vão. O relatório Perfis de aço sugere a das vigas mistas")


GRUPO_FLAMBAGEM, EM_BRANCO = "Flambagem e travamentos", "Em branco, vale o automático. "
AJUDA_FLAMBAGEM = {
    fl.KLX: "Comprimento de flambagem no plano da alma, já com o K",
    fl.KLY: "Comprimento de flambagem no plano das mesas, já com o K",
    fl.KLZ: "Comprimento de flambagem por torção. No automático, o maior entre KLx e KLy, sem diminuir quando eles são digitados menores",
    fl.CIMA: "Distância entre os pontos que seguram a mesa de cima, a comprimida pela carga para baixo. Zero: travada em todo o comprimento. O valor digitado "
             "usa Cb = 1",
    fl.BAIXO: "Distância entre os pontos que seguram a mesa de baixo, a comprimida pela sucção do vento e junto dos apoios contínuos. Zero: travada em todo o "
              "comprimento. O valor digitado usa Cb = 1"}
NO_PILAR = {fl.CIMA: "a mesa do lado positivo do y da seção", fl.BAIXO: "a mesa do lado negativo do y da seção"}


def _propriedades_da_flambagem(pilar: bool = False, complemento: str = "") -> tuple:
    """MET.35d: os comprimentos da peça de aço; em branco, os automáticos, que a primeira linha mostra."""
    def textos(campo):
        if pilar and campo in NO_PILAR:
            return fl.rotulos(True)[campo], f"Distância entre os pontos que seguram {NO_PILAR[campo]}. Zero: travada em todo o comprimento. O valor digitado usa Cb = 1"
        return fl.ROTULOS[campo], AJUDA_FLAMBAGEM[campo]
    return (Propriedade("flamb_automatico", "Automático", GRUPO_FLAMBAGEM, CALCULADO, calcular=lambda o: o.get("flamb_automatico"),
                        ajuda="Os comprimentos que o programa achou pelas peças que travam esta, no último processamento global"),
            *(Propriedade(f"flamb_{c}", rotulo, GRUPO_FLAMBAGEM, NUMERO, grandeza="comprimento", minimo=fl.minimo(c), maximo=fl.MAXIMO, casas=3,
                          obrigatorio=False, ajuda=EM_BRANCO + ajuda + complemento) for c in fl.CAMPOS for rotulo, ajuda in (textos(c),)))


CAMPOS_FLAMBAGEM = {"flamb_automatico", *(f"flamb_{c}" for c in fl.CAMPOS)}


class _ComFlambagem:
    """MET.35d: `verificados` são os `PerfilVerificado` do último processamento global, postos pela janela."""
    verificados: tuple = ()

    def _digitados(self) -> dict:
        raise NotImplementedError

    def _da_peca(self, p) -> bool:
        return True

    def _ler_flambagem(self, chave: str):
        campo = chave.removeprefix("flamb_")
        if campo != "automatico":
            return self._digitados().get(campo)
        from estructo.unidades import formatar_numero
        achados = [p.automatico for p in self.verificados if getattr(p, "automatico", None) and self._da_peca(p)]
        if not achados:
            return "Aparece depois do processamento global"
        kx, ky, kz, lb, _baixo = (formatar_numero(max(a[c] for a in achados), 2) for c in fl.CAMPOS)
        return f"KLx {kx} m, KLy {ky} m, KLz {kz} m, Lb {lb} m nas duas mesas" + (" (o maior dos trechos)" if len(achados) > 1 else "")


def _com_flambagem(valores: dict, alteracoes: dict) -> dict:
    for c in fl.CAMPOS:
        if f"flamb_{c}" in alteracoes:
            valores = fl.com(valores, c, alteracoes[f"flamb_{c}"])
    return valores


def _medidas_do_perfil() -> tuple:
    """AS.4b: o I de altura variável não tem tabela; as medidas se digitam."""
    from estructo.modelo.perfis_metalicos import MEDIDAS_VARIAVEL
    return tuple(Propriedade(f"medida_{k}", campo[0].upper() + campo[1:], "Seção", NUMERO, grandeza="comprimento_armadura", minimo=de, maximo=ate,
                             casas=2, ajuda="A altura varia em linha reta entre as duas pontas da barra" if k < 2 else "")
                 for k, (campo, (de, ate)) in enumerate(MEDIDAS_VARIAVEL.items()))


def _com_medidas(perfil: str, alteracoes: dict) -> str:
    """O perfil com as medidas mudadas no painel."""
    from estructo.modelo import comandos as cm
    from estructo.modelo.perfis_metalicos import medidas_do_variavel, nome_variavel
    medidas = medidas_do_variavel(perfil)
    if not medidas:
        return perfil
    try:
        return nome_variavel(*(alteracoes.get(f"medida_{k}", v) for k, v in enumerate(medidas)))
    except ValueError as e:
        raise cm.ComandoRecusado(str(e)) from None


def _texto_do_grupo(edificio, objeto) -> str:
    """MET.21h."""
    from estructo.modelo.grupos_de_perfis import texto
    alvo = getattr(objeto, "obj", None) or objeto._elemento()  # noqa: SLF001 (a barra guarda em `obj`)
    return texto(edificio, alvo) if edificio is not None else "—"


def _ocultos_pelo_perfil(valores: dict[str, Any]) -> set[str]:
    """Com perfil, somem as medidas do concreto; sem ele, a lista de perfis."""
    familia = valores.get("perfil_familia")
    if familia is None or not isinstance(familia, str):
        return set()
    return set(SO_DO_CONCRETO) if familia else {"perfil", "grupo_perfil", "contraflecha", *CAMPOS_FLAMBAGEM}


def _familia_do_perfil(objeto) -> str:
    from estructo.modelo.barras_de_aco import familia_de
    return familia_de(objeto.get("perfil") or "")


def _perfil_da_familia(objeto, familia: str) -> str:
    from estructo.modelo.barras_de_aco import parecido
    return parecido(objeto.get("perfil") or "", familia)


def _tem_perfil(edificio, objetos) -> bool:
    return bool(_propriedades_do_perfil(edificio, objetos))


def descricao_pilar(edificio: Edificio, objetos=()) -> DescricaoObjeto:
    plantas = _plantas(edificio) or (("(sem plantas)", ""),)
    return DescricaoObjeto("Pilar", "pilar", (
        Propriedade("nome", "Nome", "Identificação", TEXTO, botoes=BOTOES_TITULO),
        Propriedade("planta_secao", "Seção na planta", "Seção", CALCULADO, calcular=lambda o: o.get("planta_secao")),
        Propriedade("escopo", "Alterar a seção em", "Seção", ESCOLHA, opcoes=ESCOPOS),
        *_propriedades_do_perfil(edificio, objetos),
        Propriedade("b", "Dimensão b (Ø no circular)", "Seção", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                    minimo_inclusivo=False, casas=1),
        Propriedade("h", "Dimensão h", "Seção", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                    minimo_inclusivo=False, casas=1),
        Propriedade("forma", "Forma", "Seção", ESCOLHA, opcoes=_opcoes(el.FORMAS_PILAR)),
        # K.2e3 (D-83): abas do Em L, do Em U e do Em T (20/11/2026), cada uma com comprimento e espessura; em branco
        # nas outras formas
        Propriedade("aba1_c", "Aba 1 (L: x; U: alma; T: mesa): comprimento", "Seção", NUMERO,
                    grandeza="dimensao_secao", minimo=0.0, minimo_inclusivo=False, casas=1),
        Propriedade("aba1_e", "Aba 1: espessura", "Seção", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                    minimo_inclusivo=False, casas=1),
        Propriedade("aba2_c", "Aba 2 (L: y; U: esquerda; T: alma): comprimento", "Seção", NUMERO,
                    grandeza="dimensao_secao", minimo=0.0, minimo_inclusivo=False, casas=1),
        Propriedade("aba2_e", "Aba 2: espessura", "Seção", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                    minimo_inclusivo=False, casas=1),
        Propriedade("aba3_c", "Aba 3 (U: direita): comprimento", "Seção", NUMERO, grandeza="dimensao_secao",
                    minimo=0.0, minimo_inclusivo=False, casas=1),
        Propriedade("aba3_e", "Aba 3: espessura", "Seção", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                    minimo_inclusivo=False, casas=1),
        Propriedade("canto_abas", "Canto do L", "Seção", ESCOLHA, opcoes=_opcoes(el.CANTOS_ABAS)),
        Propriedade("insercao", "Ponto de inserção", "Seção", ESCOLHA, opcoes=_opcoes(el.INSERCOES_PILAR)),
        Propriedade("angulo", "Ângulo de inserção", "Seção", NUMERO, grandeza="angulo", casas=1),
        Propriedade("revestimento", "Revestimento", "Seção", NUMERO, grandeza="dimensao_secao", minimo=0.0, casas=1),
        Propriedade("nasce_pavimento_id", "Nasce na planta", "Plantas", ESCOLHA, opcoes=plantas),
        Propriedade("morre_pavimento_id", "Morre na planta", "Plantas", ESCOLHA, opcoes=plantas),
        Propriedade("nasce_em", "Nasce em", "Plantas", ESCOLHA,
                    opcoes=tuple((curto(x), x) for x in el.APOIOS_PILAR)),
        Propriedade("plantas", "Lances", "Plantas", CALCULADO, calcular=lambda o: o.get("plantas")),
        *_moldada_no_local(edificio),
        Propriedade("trabalho", "Trabalha em", "Modelo", ESCOLHA, opcoes=_opcoes(el.TRABALHO_PILAR)),
        Propriedade("recebe_vento", "Recebe vento", "Modelo", ESCOLHA, opcoes=SIM_NAO),
        Propriedade("inclinado", "Inclinado", "Modelo", ESCOLHA, opcoes=SIM_NAO),
        # D-576: deslocamento do topo em relação à base (o pilar inclinado; as pontas também se ajustam na planta)
        Propriedade("topo_dx", "Inclinado: deslocamento do topo em x", "Modelo", NUMERO, grandeza="comprimento",
                    casas=3),
        Propriedade("topo_dy", "Inclinado: deslocamento do topo em y", "Modelo", NUMERO, grandeza="comprimento",
                    casas=3),
        Propriedade("verificar_interferencias", "Verificar interferências", "Modelo", ESCOLHA, opcoes=SIM_NAO),
        Propriedade("pilar_parede", "Pilar-parede", "Modelo", ESCOLHA, opcoes=_opcoes(el.PILAR_PAREDE)),
        Propriedade("nao_linearidade", "Não linearidade física", "Modelo", ESCOLHA,
                    opcoes=_opcoes(el.NAO_LINEARIDADE_PILAR)),
        Propriedade("vinculo", "Vínculo na grelha", "Grelha", ESCOLHA, opcoes=_opcoes(el.VINCULOS_PILAR)),
        # mola de rotação em kN·m/rad: a grandeza momento com o radiano adimensional
        Propriedade("mola_rotacao", "Mola de rotação (por rad)", "Grelha", NUMERO, grandeza="momento",
                    minimo=0.0, obrigatorio=False),
        Propriedade("mola_translacao", "Mola de translação", "Grelha", NUMERO, grandeza="forca_por_comprimento",
                    minimo=0.0, obrigatorio=False),
        Propriedade("folga_positiva", "Folga +", "Grelha", NUMERO, grandeza="dimensao_secao", minimo=0.0, casas=1),
        Propriedade("folga_negativa", "Folga −", "Grelha", NUMERO, grandeza="dimensao_secao", minimo=0.0, casas=1),
        Propriedade("puncao_obrigatoria", "Armadura de punção obrigatória", "Grelha", ESCOLHA, opcoes=SIM_NAO),
        # D-185: a base do pórtico é por pilar (aba Pórtico do TQS), vazio = critérios do pórtico, 0 = restrito
        Propriedade("base_articulada_portico", "Articular a base", "Pórtico", ESCOLHA, opcoes=(*SIM_NAO, *_mola_da_placa(objetos))),
        Propriedade("mola_base_horizontal", "Mola da base em X e Y", "Pórtico", NUMERO,
                    grandeza="forca_por_comprimento", minimo=0.0, obrigatorio=False),
        Propriedade("mola_base_torcao", "Mola da base em torno de Z (por rad)", "Pórtico", NUMERO, grandeza="momento",
                    minimo=0.0, obrigatorio=False),
        Propriedade("mola_base_rotacao", "Mola da base em torno de X e Y (por rad)", "Pórtico", NUMERO,
                    grandeza="momento", minimo=0.0, obrigatorio=False),
        Propriedade("detalhar", "Detalhar", "Detalhamento", ESCOLHA, opcoes=SIM_NAO),
        # BR.2 (D-1400): a broca sai da folha de pilares e vai detalhada como estaca na prancha de fundações
        Propriedade("estaca_broca", "Estaca broca", "Detalhamento", ESCOLHA, opcoes=SIM_NAO),
        Propriedade("cobrimento", "Cobrimento diferenciado", "Detalhamento", NUMERO, grandeza="dimensao_secao",
                    minimo=0.0, minimo_inclusivo=False, casas=1, obrigatorio=False),
        Propriedade("ambiente", "Exposição", "Detalhamento", ESCOLHA, opcoes=_opcoes(el.AMBIENTES)),
        Propriedade("fck", "fck diferenciado", "Detalhamento", NUMERO, grandeza="resistencia", minimo=20.0,
                    maximo=90.0, casas=0, obrigatorio=False),
        Propriedade("altura_fundacao", "Altura da fundação", "Detalhamento", NUMERO, grandeza="dimensao_secao",
                    minimo=0.0, minimo_inclusivo=False, casas=1, obrigatorio=False),
        *_calice(edificio),
        Propriedade("rebaixo_base", "Rebaixo da base", "Detalhamento", NUMERO, grandeza="dimensao_secao", casas=1),
        Propriedade("desnivel_topo", "Desnível do topo", "Detalhamento", NUMERO, grandeza="dimensao_secao", casas=1,
                    ajuda=AJUDA_DESNIVEL, figura="desnivel"),
        Propriedade("simula_cortina", "Simula cortina", "Detalhamento", ESCOLHA, opcoes=SIM_NAO),
        Propriedade("flambagem_x", "Coef. de flambagem X", "Detalhamento", NUMERO, grandeza="adimensional",
                    minimo=0.0, minimo_inclusivo=False),
        Propriedade("flambagem_y", "Coef. de flambagem Y", "Detalhamento", NUMERO, grandeza="adimensional",
                    minimo=0.0, minimo_inclusivo=False),
        Propriedade("pe_direito_duplo", "Pé-direito duplo", "Detalhamento", ESCOLHA, opcoes=SIM_NAO),
        *(_propriedades_da_flambagem(pilar=True, complemento=". Vale para os lances de «Alterar a seção em»") if _tem_perfil(edificio, objetos) else ()),
    ))


# K.9a (D-112): nível auxiliar da planta (PAX do TQS); os desníveis dos níveis ficam nos Dados do edifício
AJUDA_NIVEL_AUXILIAR = ("Nível auxiliar da planta onde o elemento fica (patamar de escada e a viga "
                        "que o apoia). O desnível de cada nível é dado na aba Pavimentos dos Dados do edifício.")
NIVEIS_AUXILIARES = (("No nível da planta", 0),) + tuple((f"Nível auxiliar {n}", n) for n in range(1, 10))


def _moldada_no_local(edificio) -> tuple:
    """PRE.4: a marca da viga ou do pilar que se concreta na obra, só no edifício pré-moldado."""
    from estructo.modelo.pre_moldado import e_pre_moldado
    if edificio is None or not e_pre_moldado(edificio):
        return ()
    return (Propriedade("moldada_no_local", "Moldada no local", "Modelo", ESCOLHA, opcoes=SIM_NAO,
                        ajuda="No edifício pré-moldado, vigas e pilares são peças de fábrica. A peça moldada no local fica "
                              "fora da lista, dos avisos e das pranchas de peças pré-moldadas. No edifício misto, a viga e o pilar novos nascem "
                              "moldados no local: escolha Não para torná-los peças pré-moldadas."),)


def _calice(edificio) -> tuple:
    """PRE.14: o cálice do pilar pré-moldado; o comprimento embutido é a «Altura da fundação»."""
    from estructo.concreto.calice import INTERFACES
    from estructo.modelo.pre_moldado import e_pre_moldado
    if edificio is None or not e_pre_moldado(edificio):
        return ()
    return (Propriedade("calice_interface", "Cálice: interface", "Detalhamento", ESCOLHA,
                        opcoes=(("Conforme os critérios", ""), *_opcoes(INTERFACES)),
                        ajuda="Superfície do furo e do pilar no trecho embutido. <b>Rugosa:</b> 3 mm a cada 3 cm. <b>Com chaves:</b> "
                              "1 cm a cada 5 cm."),
            Propriedade("calice_parede", "Cálice: parede", "Detalhamento", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                        minimo_inclusivo=False, casas=1, obrigatorio=False,
                        ajuda="Espessura da parede do colarinho. Em branco, a dos critérios. O colarinho sobe do topo do bloco ou da "
                              "sapata até o nível da planta (o desnível do topo da fundação)."))


_G_PECA = "Peça pré-moldada"
AJUDA_SECAO_PECA = ("Seção da viga pré-moldada dentro da largura × altura da viga; a mesa mais larga tem sempre a largura "
                    "dela. Vale no volume, no peso e na prancha de fôrma. <b>O cálculo do edifício ainda usa a seção "
                    "retangular.</b> No trecho com largura própria, a peça é retangular.")
AJUDA_DENTE = ("Rebaixo do fundo na ponta da peça (dente Gerber). O comprimento é medido da ponta da peça; a altura, do topo da "
               "viga ao fundo do dente. Em zero, sem dente. Vale em cada peça da viga; a ponta em balanço não tem dente.")

AJUDA_CAPA = ("Concreto moldado no local sobre a peça, que a solidariza com a laje. O topo da capa fica no nível da viga e a peça "
              "desce. Em zero, sem capa. Aparece no 3D com cor própria.")


AJUDA_LIGACAO = ("Quando a ligação passa a transmitir momento. <b>Solidarizada:</b> articulada no peso próprio e, nas outras "
                 "cargas, com o engaste da ponta (Articular trecho) ou o padrão dos critérios. <b>Não solidarizada:</b> articulada "
                 "em tudo. <b>Solidarizada na montagem:</b> com o engaste também no peso próprio; o balanço precisa dela. "
                 "Conforme a capa: solidarizada quando há capa.")


def _medida_da_peca(chave: str, rotulo: str, ajuda: str = "", **extra) -> Propriedade:
    return Propriedade(chave, rotulo, _G_PECA, NUMERO, grandeza="dimensao_secao", minimo=0.0, casas=1, ajuda=ajuda, **extra)


def _propriedades_da_peca() -> tuple:
    """PRE.4b (D-2787): a seção de catálogo e o dente nas pontas."""
    from estructo.geometria import secoes_pecas as sp
    return (
        Propriedade("secao_peca", "Seção", _G_PECA, ESCOLHA, opcoes=_opcoes(sp.FORMAS), ajuda=AJUDA_SECAO_PECA),
        _medida_da_peca("peca_alma", "Alma: espessura", "Na calha, a de cada parede."),
        _medida_da_peca("peca_bs", "Mesa sup.: largura", "Em branco, a largura da viga.", obrigatorio=False),
        _medida_da_peca("peca_hs", "Mesa sup.: espessura"),
        _medida_da_peca("peca_ms", "Mesa sup.: mísula", "Altura do trecho inclinado entre a mesa e a alma."),
        _medida_da_peca("peca_bi", "Mesa inf.: largura", "Em branco, a largura da viga.", obrigatorio=False),
        _medida_da_peca("peca_hi", "Mesa inf.: espessura", "Na calha, a espessura do fundo."),
        _medida_da_peca("peca_mi", "Mesa inf.: mísula", "Altura do trecho inclinado entre a mesa e a alma."),
        _medida_da_peca("peca_macico", "Alma engrossada", "Comprimento, a partir de cada ponta da peça, em "
                        "que a alma tem a largura da mesa mais estreita. Em zero, a alma é fina até a ponta."),
        Propriedade("peca_lado", "Aba do L", _G_PECA, ESCOLHA, opcoes=_opcoes(sp.LADOS),
                    ajuda="Lado da aba para quem olha do início para o fim da viga."),
        _medida_da_peca("dente_inicio_c", "Dente início: compr.", AJUDA_DENTE),
        _medida_da_peca("dente_inicio_h", "Dente início: altura", AJUDA_DENTE),
        _medida_da_peca("dente_fim_c", "Dente fim: compr.", AJUDA_DENTE),
        _medida_da_peca("dente_fim_h", "Dente fim: altura", AJUDA_DENTE),
        Propriedade("dente_so_nas_pontas", "Dente só nas pontas", _G_PECA, ESCOLHA, opcoes=SIM_NAO,
                    ajuda="Na viga de vários vãos, sem dente nos apoios do meio."),
        _medida_da_peca("capa_h", "Capa: espessura", AJUDA_CAPA),
        _medida_da_peca("capa_b", "Capa: largura da mesa", "Largura da mesa moldada no local, centrada na face de cima "
                        "da peça. Em branco, a largura dessa face.", obrigatorio=False),
        _medida_da_peca("capa_alma_h", "Capa: altura total", "Da face de cima da peça ao topo da capa, quando a laje "
                        "apoia sobre a peça e o vão entre as lajes é concretado. Em branco, só a espessura da capa.",
                        obrigatorio=False),
        _medida_da_peca("capa_alma_b", "Capa: largura sob a mesa", "Largura do concreto entre a face de cima da peça "
                        "e a mesa. Em branco, a largura dessa face.", obrigatorio=False),
        _medida_da_peca("alca_ponta", "Alça até a ponta", "Das alças de içamento a cada ponta da peça. Em branco, a dos critérios: 20 % do "
                        "comprimento ou a que iguala o momento na alça e o do meio. O memorial traz os momentos e a segurança ao tombamento lateral.",
                        obrigatorio=False),
        Propriedade("capa_ligacao", "Ligação com o apoio", _G_PECA, ESCOLHA, opcoes=_opcoes(el.LIGACAO_PRE), ajuda=AJUDA_LIGACAO),
    )


def descricao_viga(edificio, objetos=()) -> DescricaoObjeto:
    """As propriedades da viga; no edifício pré-moldado, com a marca «Moldada no local» (PRE.4), a seção e o dente."""
    if perfis := _propriedades_do_perfil(edificio, objetos):           # MET.20b
        props = DESCRICAO_VIGA.propriedades
        k = next(i for i, p in enumerate(props) if p.chave == "b")
        props = (*props[:k], *perfis, _contraflecha(), *props[k:], *_propriedades_da_flambagem(complemento=". Vale para cada vão da viga"))
        if edificio is not None and e_misto(edificio):                 # D-4611: a viga do misto é de concreto, pré-moldada ou de aço
            k = next(i for i, p in enumerate(props) if p.chave == "trabalho")
            props = (*props[:k], *_moldada_no_local(edificio), *props[k:], *_propriedades_da_peca())
        return dataclasses.replace(DESCRICAO_VIGA, propriedades=props)
    marca = _moldada_no_local(edificio)
    if not marca:
        return DESCRICAO_VIGA
    props = list(DESCRICAO_VIGA.propriedades)
    k = next(i for i, p in enumerate(props) if p.chave == "trabalho")
    return dataclasses.replace(DESCRICAO_VIGA, propriedades=(*props[:k], *marca, *props[k:], *_propriedades_da_peca()))


DESCRICAO_VIGA = DescricaoObjeto("Viga", "viga", (
    Propriedade("nome", "Nome", "Identificação", TEXTO, botoes=BOTOES_TITULO),
    Propriedade("alinhamento", "Alinhada pela", "Seção", ESCOLHA, opcoes=_opcoes(el.ALINHAMENTOS_VIGA)),
    Propriedade("b", "Largura", "Seção", NUMERO, grandeza="dimensao_secao", minimo=0.0, minimo_inclusivo=False,
                casas=1),
    Propriedade("h", "Altura", "Seção", NUMERO, grandeza="dimensao_secao", minimo=0.0, minimo_inclusivo=False,
                casas=1),
    Propriedade("dfs", "DFS (desnível do topo)", "Seção", NUMERO, grandeza="dimensao_secao", casas=1,
                ajuda=AJUDA_DESNIVEL, figura="desnivel"),
    # viga inclinada (rampa, exemplo VR3 do escritório, 18/11/2026): o DFS acima vale no início; em branco = horizontal
    Propriedade("dfs_fim", "DFS no fim (rampa)", "Seção", NUMERO, grandeza="dimensao_secao", casas=1,
                obrigatorio=False, ajuda="Desnível do topo no ponto final da viga, mesma convenção do DFS. Em branco, "
                "a viga é horizontal; preenchido, a viga é inclinada (rampa) e o detalhe sai inclinado, em verdadeira "
                "grandeza. A força normal da rampa não é considerada."),
    Propriedade("nivel_auxiliar", "Nível", "Seção", ESCOLHA, opcoes=NIVEIS_AUXILIARES, ajuda=AJUDA_NIVEL_AUXILIAR),
    Propriedade("excentricidade", "Excentricidade", "Seção", NUMERO, grandeza="dimensao_secao", casas=1),
    Propriedade("mesa", "Mesa colaborante", "Modelo", ESCOLHA, opcoes=_opcoes(el.MESA_COLABORANTE)),
    Propriedade("mesa_largura", "Largura da mesa (fixa)", "Modelo", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                minimo_inclusivo=False, casas=1, obrigatorio=False),
    Propriedade("engaste_inicio", "Engastar o início", "Modelo", ESCOLHA, opcoes=SIM_NAO),
    Propriedade("engaste_fim", "Engastar o fim", "Modelo", ESCOLHA, opcoes=SIM_NAO),
    Propriedade("sem_peso_proprio", "Desabilitar peso próprio", "Modelo", ESCOLHA, opcoes=SIM_NAO),
    Propriedade("trabalho", "Trabalha como", "Modelo", ESCOLHA, opcoes=_opcoes(el.TRABALHO_VIGA)),
    Propriedade("divisor_torcao", "Divisor de inércia à torção", "Modelo", NUMERO, grandeza="adimensional",
                minimo=0.0, minimo_inclusivo=False, obrigatorio=False),
    Propriedade("divisor_flexao", "Divisor de inércia à flexão", "Modelo", NUMERO, grandeza="adimensional",
                minimo=0.0, minimo_inclusivo=False, obrigatorio=False),
    Propriedade("viga_faixa", "Calcular como viga-faixa", "Modelo", ESCOLHA, opcoes=SIM_NAO),
    Propriedade("transicao", "Viga de transição", "Modelo", ESCOLHA, opcoes=_opcoes(el.TRANSICAO_VIGA)),
    Propriedade("apoia_pilar_pelas_faces", "Pode apoiar pilar pelas faces", "Interseções", ESCOLHA, opcoes=SIM_NAO),
    Propriedade("independe_laje_esquerda", "Independe de laje à esquerda", "Interseções", ESCOLHA, opcoes=SIM_NAO),
    Propriedade("independe_laje_direita", "Independe de laje à direita", "Interseções", ESCOLHA, opcoes=SIM_NAO),
    Propriedade("temperatura", "Variação de temperatura", "Temperatura e retração", ESCOLHA, opcoes=SIM_NAO),
    Propriedade("retracao", "Retração equivalente", "Temperatura e retração", ESCOLHA, opcoes=SIM_NAO),
    Propriedade("detalhar", "Detalhar", "Detalhamento", ESCOLHA, opcoes=_opcoes(el.DETALHAR_VIGA)),
    Propriedade("trava_pilares", "Trava pilares (pé-direito duplo)", "Detalhamento", ESCOLHA, opcoes=SIM_NAO),
    Propriedade("protensao", "Protensão", "Detalhamento", ESCOLHA, opcoes=_opcoes(el.PROTENSAO_VIGA),
                ajuda="Viga protendida ou viga faixa protendida: a viga abre no editor de armaduras como protendida, "
                "com a aba «Protensão» e a elevação dos cabos (pós-tração, monocordoalha engraxada)."),
    Propriedade("cobrimento", "Cobrimento diferenciado", "Detalhamento", NUMERO, grandeza="dimensao_secao",
                minimo=0.0, minimo_inclusivo=False, casas=1, obrigatorio=False),
    Propriedade("ambiente", "Exposição", "Detalhamento", ESCOLHA, opcoes=_opcoes(el.AMBIENTES)),
    Propriedade("simula_cortina", "Simula cortina", "Detalhamento", ESCOLHA, opcoes=SIM_NAO),
    Propriedade("adaptacao_plastica", "Adaptação plástica (torção de compatibilidade)", "Detalhamento", ESCOLHA,
                opcoes=SIM_NAO),
    # FR.3 (procedimento França 9074, D-1163): balancim, gancho de fachada ou impacto de veículo na borda da viga;
    # verificação local, a armadura soma-se a um ramo do estribo (fechado)
    Propriedade("acao_local", "Ação local na borda", "Ações na borda", ESCOLHA, opcoes=_opcoes(el.ACOES_LOCAIS_VIGA),
                ajuda="Balancim, gancho de manutenção de fachada ou impacto de veículo apoiado na borda da viga. O "
                "momento por metro dobra a alma no sentido da largura; a armadura dele soma-se a um ramo do estribo, "
                "que fica fechado. Verificação local, fora das combinações (NBR 8681, ação excepcional). Viga "
                "invertida em área de circulação de veículos: marcar impacto mesmo sem indicação."),
    Propriedade("acao_local_inversao", "Inversão da viga (gancho)", "Ações na borda", NUMERO,
                grandeza="dimensao_secao", minimo=0.0, maximo=5.0, casas=1,
                ajuda="Altura da viga acima da laje, onde o gancho é preso. Até 30 cm, a viga com gancho fica só com "
                "a armadura mínima; acima de 75 cm, fora do campo do procedimento (aviso)."),
))


# --- J.9: edição numa ocorrência do pavimento tipo ----------------------------------------------------
TODAS_OCORRENCIAS = 0


def com_ocorrencia(descricao: DescricaoObjeto, repeticoes: int) -> DescricaoObjeto:
    """A descrição com o grupo Ocorrência (logo depois da identificação), para a planta que se repete: "Editar em"
    todas as ocorrências (o tipo) ou só numa, e as exceções dela. Planta com uma ocorrência só fica como está."""
    if repeticoes <= 1:
        return descricao
    opcoes = (("Todas (o tipo)", TODAS_OCORRENCIAS),
              *((f"Ocorrência {n}", n) for n in range(1, repeticoes + 1)))
    extras = (Propriedade("ocorrencia", "Editar em", "Ocorrência", ESCOLHA, opcoes=opcoes),
              Propriedade("excecoes_ocorrencia", "Diferenças do tipo", "Ocorrência", CALCULADO,
                          calcular=lambda o: o.get("excecoes_ocorrencia")))
    props = list(descricao.propriedades)
    k = next((i for i, x in enumerate(props) if x.grupo != "Identificação"), len(props))
    return DescricaoObjeto(descricao.tipo, descricao.icone, (*props[:k], *extras, *props[k:]))


class _NaOcorrencia:
    """Mistura dos adaptadores de pilar, viga e laje (J.9): com uma ocorrência escolhida, os campos mostram o elemento
    como ele é nela (`pavimento_tipo.ler`) e os que não variam por ocorrência ficam travados. A gravação vai pelo
    comando de domínio `definir_na_ocorrencia` (a janela principal), não por aqui."""
    ocorrencia = TODAS_OCORRENCIAS
    pavimento_ocorrencia: str | None = None

    def _elemento(self):
        raise NotImplementedError

    def na_ocorrencia(self) -> bool:
        return bool(self.ocorrencia) and self.pavimento_ocorrencia is not None

    def _ler_na_ocorrencia(self, chave: str):
        from estructo.modelo import pavimento_tipo as pt
        if chave == "ocorrencia":
            return self.ocorrencia
        if chave == "excecoes_ocorrencia":
            if not self.na_ocorrencia():
                return "—"
            valores = self._elemento().excecoes.get(pt.chave(self.pavimento_ocorrencia, self.ocorrencia), {})
            return ", ".join(sorted(valores)) if valores else "nenhuma"
        if self.na_ocorrencia() and chave in pt.campos_variaveis(self._elemento()):
            visto = pt.ler(self._elemento(), self.pavimento_ocorrencia, self.ocorrencia)
            return pt.valor_no_tipo(visto, self.pavimento_ocorrencia, chave)
        return _NADA

    def fixos_na_ocorrencia(self) -> set[str]:
        """Campos que não variam por ocorrência: travados (com o valor à vista) enquanto uma ocorrência está escolhida."""
        from estructo.modelo import pavimento_tipo as pt
        if not self.na_ocorrencia():
            return set()
        variaveis = pt.campos_variaveis(self._elemento())
        return ({f.name for f in fields(self._elemento())} | {"escopo"}) - variaveis


_NADA = object()


class AtributosPilar(_NaOcorrencia, _ComFlambagem):
    """Vê o pilar como dicionário para o inspector. "b" e "h" são da planta de trabalho (ou da
    primeira planta do pilar, se ele não passa por ela); "escopo" fica no adaptador."""

    tipo_titulo = "Pilar"

    def __init__(self, edificio: Edificio, pilar: el.Pilar, pavimento_id: str | None) -> None:
        self.edificio, self.pilar = edificio, pilar
        self.pavimento_id = pavimento_id
        self.escopo = "todas"

    def titulos_em_uso(self) -> list[str]:
        """Pilares numeram por edifício."""
        return [p.nome for p in self.edificio.pilares]

    def _lance(self) -> el.LancePilar | None:
        return self.pilar.lance(self.pavimento_id or "") or (self.pilar.lances[0] if self.pilar.lances else None)

    def _digitados(self) -> dict:
        return getattr(self._lance(), "flambagem", {})

    def _da_peca(self, p) -> bool:
        lance = self._lance()
        return lance is not None and any(planta == lance.pavimento_id for planta, _oc in p.lances)

    def _nome_planta(self, pav_id: str) -> str:
        return next((p.nome for p in self.edificio.pavimentos if p.id == pav_id), "—")

    def travados(self) -> set[str]:
        """Pilar poligonal (grip de vértice, D-42): b e h não descrevem a seção; o campo fica vazio e travado."""
        lance = self._lance()
        return {"b", "h"} if lance is not None and lance.poligono else set()

    @staticmethod
    def ocultos_para(valores: dict[str, Any]) -> set[str]:
        """AB.6 (06/12/2026): campos que não se aplicam à forma escolhida NA TELA (antes do Aplicar): as abas além das
        da forma (L e T têm 2, U tem 3, as outras nenhuma) e o canto do L fora do Em L. Só some da tela; nada se apaga."""
        forma = valores.get("forma")
        de_aco = _ocultos_pelo_perfil(valores)
        if "forma" in de_aco:
            return de_aco | {f"aba{k}_{m}" for k in (1, 2, 3) for m in ("c", "e")} | {"canto_abas"}
        if not isinstance(forma, str):            # vários valores: mostra tudo
            return de_aco
        n = el.FORMAS_COM_ABAS.get(forma, 0)
        ocultos = {f"aba{k}_{m}" for k in range(n + 1, 4) for m in ("c", "e")}
        if forma != "Em L":
            ocultos.add("canto_abas")
        return ocultos | de_aco

    def _elemento(self):
        return self.pilar

    def get(self, chave: str, padrao: Any = None) -> Any:
        lido = self._ler_na_ocorrencia(chave)
        if lido is not _NADA:
            return MOLA if chave == "base_articulada_portico" and not lido and _placa_com_mola(self) else lido
        if chave == "escopo":
            return self.escopo
        if chave in CAMPOS_FLAMBAGEM:
            return self._ler_flambagem(chave)
        if chave == "base_articulada_portico" and _placa_com_mola(self):
            return MOLA
        if chave == "perfil":
            return getattr(self._lance(), "perfil", "")
        if chave == "perfil_familia":
            return _familia_do_perfil(self)
        if chave[:3] == "aba" and chave[4:5] == "_":
            lance = self._lance()
            k, i = int(chave[3]) - 1, 0 if chave.endswith("_c") else 1
            if lance is None or not lance.abas or k >= len(lance.abas):
                return None                           # K.2e3: em branco fora do L e do U
            return lance.abas[k][i]
        if chave in ("b", "h"):
            lance = self._lance()
            if lance is not None and lance.poligono:
                return None                           # pedido de 10/11/2026 00h02: em branco
            return getattr(lance, chave) if lance else None
        if chave == "planta_secao":
            lance = self._lance()
            if lance is None:
                return "—"
            # convenção do TQS (D-590): o lance da planta X é o que chega a ela, de baixo
            abaixo = el.planta_vizinha(self.edificio, lance.pavimento_id, -1)
            if not abaixo:
                return self._nome_planta(lance.pavimento_id)
            return f"de {self._nome_planta(abaixo)} a {self._nome_planta(lance.pavimento_id)}"
        if chave == "plantas":
            n = len(self.pilar.lances)
            return f"{n} planta{'s' if n != 1 else ''}" if n else "nenhuma (defina nasce e morre)"
        return getattr(self.pilar, chave, padrao)

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    def estado(self) -> tuple:
        """Instantâneo para o desfazer (o pilar inteiro e o escopo)."""
        return copy.deepcopy(self.pilar), self.escopo

    def restaurar(self, estado: tuple) -> None:
        pilar, self.escopo = estado
        for f in fields(el.Pilar):
            setattr(self.pilar, f.name, copy.deepcopy(getattr(pilar, f.name)))

    def __setitem__(self, chave: str, valor: Any) -> None:
        if chave == "escopo":
            self.escopo = valor
        elif chave == "base_articulada_portico":
            if valor != MOLA:                                                      # MET.43c: a mola só vem da ligação calculada
                self.pilar.base_articulada_portico, self.pilar.semirrigidas = valor, {}
        elif chave in CAMPOS_FLAMBAGEM:
            lance = self._lance()
            if lance is not None:
                iguais = [lc for lc in self.pilar.lances if self.escopo != "atual" and lc.perfil == lance.perfil]
                for lc in iguais or [lance]:
                    lc.flambagem = _com_flambagem(lc.flambagem, {chave: valor})
        elif chave in ("perfil", "perfil_familia"):
            lance = self._lance()
            if lance is not None:
                nome = valor if chave == "perfil" else _perfil_da_familia(self, valor)
                el.alterar_secao(self.pilar, lance.pavimento_id, escopo=self.escopo, perfil=nome)
        elif chave in ("b", "h"):
            lance = self._lance()
            if lance is not None:
                el.alterar_secao(self.pilar, lance.pavimento_id, escopo=self.escopo, **{chave: valor})
        elif chave[:3] == "aba" and chave[4:5] == "_":
            lance = self._lance()
            k, i = int(chave[3]) - 1, 0 if chave.endswith("_c") else 1
            if lance is not None and lance.abas and k < len(lance.abas):
                antes = [tuple(a) for a in lance.abas]
                alvos = [lance] if self.escopo == "atual" else [lc for lc in self.pilar.lances if lc.abas == antes]
                for lc in alvos:
                    novas = [list(a) for a in lc.abas]
                    novas[k][i] = float(valor)
                    el.definir_abas(self.pilar, lc, [tuple(a) for a in novas])
        elif chave == "forma" and valor in el.FORMAS_COM_ABAS:
            # K.2e3: Em L / Em U / Em T a partir da caixa b × h atual (sai do poligonal)
            self.pilar.forma = valor
            for lc in self.pilar.lances:
                if not lc.abas or len(lc.abas) != el.FORMAS_COM_ABAS[valor]:
                    el.definir_abas(self.pilar, lc, el.abas_padrao(valor, lc.b, lc.h))
        elif chave == "forma" and valor in ("Retangular", "Circular") and (self._lance() is not None
                                                                         and self._lance().poligono):
            # 10/11/2026: com b e h travados no poligonal, a Forma Retangular volta a seção ao b × h guardado (D-42);
            # K.2e1: a Circular também sai do polígono, com o diâmetro = b guardado
            lance = self._lance()
            el.alterar_secao(self.pilar, lance.pavimento_id, escopo=self.escopo, b=lance.b)
            self.pilar.forma = valor
        else:
            setattr(self.pilar, chave, valor)
            if chave == "forma":
                for lc in self.pilar.lances:          # K.2e3: fora do L e do U, a caixa b × h volta a ser a seção
                    el.definir_abas(self.pilar, lc, None)
            if chave in ("nasce_pavimento_id", "morre_pavimento_id"):
                el.sincronizar_lances(self.edificio, self.pilar)
            elif chave in ("inclinado", "topo_dx", "topo_dy"):     # D-576: os cortes nas plantas se refazem
                from estructo.modelo import pilar_inclinado
                pilar_inclinado.atualizar(self.edificio, self.pilar)


AJUDA_REBAIXO = ("Rebaixo da laje em relação ao nível do pavimento. <b>Positivo</b>: a face de cima fica "
                 "<b>abaixo</b> do nível (como o DFS da viga).")

def _mola_adotada(o) -> str:
    """BE.2 (D-2093): de onde sai a mola de cada nó da laje sobre base elástica, na ordem da grelha (BE.4, D-2092)."""
    if (o.get("base_elastica_kv") or 0.0) > 0.0:
        return "kv digitado × área de cada nó"
    if (o.get("base_elastica_tensao_admissivel") or 0.0) > 0.0:
        return "kv pela tensão admissível × área de cada nó"
    if o.get("base_elastica_nspt"):
        return "kv pelo NSPT da sondagem × área de cada nó"
    if (o.get("base_elastica") or 0.0) > 0.0:
        return "Mola por nó digitada (BEL do TQS)"
    return "Não (laje comum)"


# BE.2 (D-2093): laje sobre base elástica (radier, piso sobre o solo; «BEL» do TQS): os campos do BE.1/BE.4 no painel
AJUDA_BASE_ELASTICA = ("Laje apoiada no solo (radier, piso sobre o solo): uma mola vertical em cada nó da malha da "
                       "grelha. A mola sai do primeiro preenchido: <b>kv</b> digitado, <b>tensão admissível</b> (kv pela "
                       "tabela do escritório ou por Bowles, nos critérios), <b>NSPT</b> da sondagem mais próxima, ou a "
                       "<b>mola por nó</b> digitada (o BEL do TQS). Com kv, cada nó recebe kv × a área dele; na ida ao "
                       "TQS vai kv × espaçamento² da malha. A carga que vai ao solo não desce às vigas.")
PROPRIEDADES_BASE_ELASTICA = (
    Propriedade("base_elastica_adotada", "Mola do solo", "Base elástica", CALCULADO, calcular=_mola_adotada,
                ajuda=AJUDA_BASE_ELASTICA),
    Propriedade("base_elastica_kv", "kv do solo", "Base elástica", NUMERO, grandeza="peso_especifico",
                minimo=0.0,
                ajuda="Coeficiente de reação vertical do solo (kv). 0 = não usa."),
    Propriedade("base_elastica_tensao_admissivel", "σadm do solo", "Base elástica", NUMERO,
                grandeza="pressao", minimo=0.0,
                ajuda="Tensão admissível do solo. Com o kv em 0, o kv sai desta tensão pela correlação dos critérios (tabela do escritório, "
                      "padrão, ou Bowles 120·σadm). 0 = não usa."),
    Propriedade("base_elastica_nspt", "kv pelo NSPT", "Base elástica", ESCOLHA, opcoes=SIM_NAO,
                ajuda="Com kv e tensão em 0: N médio da sondagem mais próxima no bulbo abaixo da laje, tensão N/5 "
                      "(ou Teixeira, nos critérios) e kv pela correlação."),
    Propriedade("base_elastica", "Mola por nó", "Base elástica", NUMERO, grandeza="forca_por_comprimento",
                minimo=0.0,
                ajuda="Mola vertical igual em cada nó da malha, como o «BEL k» do TQS (sem área de influência). Usada "
                      "quando kv, tensão e NSPT estão vazios."),
    Propriedade("base_elastica_kx", "Mola x por nó", "Base elástica", NUMERO,
                grandeza="forca_por_comprimento", minimo=0.0,
                ajuda="Mola horizontal em x, «kx» do BEL do TQS: só vai e volta na ponte; a grelha não a usa."),
    Propriedade("base_elastica_ky", "Mola y por nó", "Base elástica", NUMERO,
                grandeza="forca_por_comprimento", minimo=0.0,
                ajuda="Mola horizontal em y, «ky» do BEL do TQS: só vai e volta na ponte; a grelha não a usa."),
)
CAMPOS_BASE_ELASTICA_HORIZONTAL = {"base_elastica_kx": 0, "base_elastica_ky": 1}

# J.3: propriedades da laje e da abertura (o contorno é editado na planta)
AJUDA_PATAMAR = ("Patamar de escada. «Sim»: a laje apoiada nos lances não conta como laje em balanço. «Não»: a maciça com menos de 19 cm e "
                 "30 % ou mais do contorno livre leva o γn da NBR 6118, 13.2.4.1. A importação do TQS traz a marca do LDF.")
DESCRICAO_LAJE = DescricaoObjeto("Laje", "laje", (
    Propriedade("nome", "Nome", "Identificação", TEXTO, botoes=BOTOES_TITULO),
    Propriedade("tipo", "Tipo", "Seção", ESCOLHA, opcoes=_opcoes([t for t in el.TIPOS_LAJE if t not in el.LAJES_DE_PAINEIS])),
    Propriedade("espessura", "Altura (h)", "Seção", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                minimo_inclusivo=False, casas=1),
    Propriedade("rebaixo", "Rebaixo", "Seção", NUMERO, grandeza="dimensao_secao", casas=1, ajuda=AJUDA_REBAIXO,
                figura="desnivel"),
    Propriedade("nivel_auxiliar", "Nível", "Seção", ESCOLHA, opcoes=NIVEIS_AUXILIARES, ajuda=AJUDA_NIVEL_AUXILIAR),
    Propriedade("patamar", "Patamar", "Modelo", ESCOLHA, opcoes=SIM_NAO, ajuda=AJUDA_PATAMAR),
    *PROPRIEDADES_BASE_ELASTICA,
))

# P.11a: a laje com fôrma (nervurada, treliçada) mostra também a fôrma, a capa e o ângulo das vigotas. A capa e o ângulo
# vão pelo comando de domínio `enchimentos.alterar_nervura` (o ângulo novo redistribui os enchimentos)
CAMPOS_NERVURA = ("nervura_capa", "nervura_angulo")
CAMPOS_ALVEOLAR = (*CAMPOS_NERVURA, "nervura_ate", "nervura_apoio", "nervura_armacao")       # PRE.8
AJUDA_ANGULO_VIGOTAS = ("Direção das vigotas (ou das nervuras em x da fôrma), do eixo x da planta, anti-horário. Mudar "
                        "o ângulo redistribui os enchimentos; os grupos de vigotas justapostas saem.")
DESCRICAO_LAJE_NERVURADA = DescricaoObjeto("Laje", "laje", (
    *(p for p in DESCRICAO_LAJE.propriedades if p.chave != "patamar"),             # só a maciça leva o γn do balanço
    Propriedade("nervura_forma", "Fôrma ou enchimento", "Nervura", CALCULADO, calcular=lambda o: o.get("nervura_forma")),
    Propriedade("nervura_capa", "Capa", "Nervura", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                minimo_inclusivo=False, casas=1),
    Propriedade("nervura_angulo", "Ângulo das vigotas", "Nervura", NUMERO, grandeza="angulo", casas=1,
                ajuda=AJUDA_ANGULO_VIGOTAS),
    Propriedade("nervura_vazios", "Enchimentos", "Nervura", CALCULADO, calcular=lambda o: o.get("nervura_vazios")),
))

# PRE.8: a alveolar muda pelo painel, não pelo tipo nem pela altura; sobre base elástica ela não existe
ARMACAO_AUTOMATICA = "\x00automatica"
DESCRICAO_LAJE_ALVEOLAR = DescricaoObjeto("Laje", "laje_alveolar", (
    *(p for p in DESCRICAO_LAJE.propriedades if p.chave in ("nome", "rebaixo", "nivel_auxiliar")),
    Propriedade("tipo", "Tipo", "Seção", CALCULADO, calcular=lambda o: o.get("tipo")),
    Propriedade("nervura_forma", "Painel", "Painéis", CALCULADO, calcular=lambda o: o.get("nervura_forma")),
    Propriedade("nervura_capa", "Capa", "Painéis", NUMERO, grandeza="dimensao_secao", minimo=0.0, casas=1,
                ajuda="Concretada no local. Zero: laje sem capa. Com capa, 3 cm ou mais."),
    Propriedade("nervura_altura", "Altura total", "Painéis", CALCULADO, calcular=lambda o: o.get("nervura_altura")),
    Propriedade("nervura_angulo", "Direção", "Painéis", NUMERO, grandeza="angulo", casas=1,
                ajuda="Direção do comprimento dos painéis, do eixo x da planta, anti-horário. Mudar redistribui os painéis."),
    Propriedade("nervura_ate", "Apoio na viga", "Painéis", ESCOLHA, opcoes=_opcoes(("Até o eixo da viga", "Passa direto pelo apoio", "Entrada fixa")),
                ajuda="Até onde o painel vai sobre a viga. «Passa direto pelo apoio» une as lajes escolhidas que o painel atravessa."),
    Propriedade("nervura_apoio", "Entrada na viga", "Painéis", NUMERO, grandeza="dimensao_secao", minimo=0.0, casas=1,
                ajuda="Quanto o painel entra na viga em «Entrada fixa» e na aba da viga em T ou L invertido. Nos outros casos, a menor "
                      "entrada sem aviso."),
    Propriedade("nervura_paineis", "Quantidade", "Painéis", CALCULADO, calcular=lambda o: o.get("nervura_paineis")),
    Propriedade("nervura_ajustes", "Recortes e pontas", "Painéis", CALCULADO, calcular=lambda o: o.get("nervura_ajustes")),
    Propriedade("nervura_tabela", "Tabela", "Tabela do fabricante", CALCULADO, calcular=lambda o: o.get("nervura_tabela")),
    Propriedade("nervura_verificacao", "Verificação", "Tabela do fabricante", CALCULADO, calcular=lambda o: o.get("nervura_verificacao")),
))


# PRE.23: o π não tem tabela do fabricante nem passa direto pelo apoio
DESCRICAO_LAJE_PI = DescricaoObjeto("Laje", "laje_pi", (
    *(dataclasses.replace(p, opcoes=_opcoes(("Até o eixo da viga", "Entrada fixa")), ajuda="Até onde o painel vai sobre a viga.")
      if p.chave == "nervura_ate" else p for p in DESCRICAO_LAJE_ALVEOLAR.propriedades if p.grupo != "Tabela do fabricante"),
    Propriedade("nervura_verificacao", "Verificação", "Armadura", CALCULADO, calcular=lambda o: o.get("nervura_verificacao")),
))


def descricao_alveolar(lajes) -> DescricaoObjeto:
    """PRE.8b: com a mesma tabela em todas as `lajes`, a armação dela se escolhe no painel."""
    if lajes and all(x.tipo == el.LAJE_PI for x in lajes):
        return DESCRICAO_LAJE_PI
    tabelas = [x.nervura.tabela for x in lajes]
    if not tabelas or tabelas[0] is None or any(t != tabelas[0] for t in tabelas[1:]):
        return DESCRICAO_LAJE_ALVEOLAR
    opcoes = (("Automática (a mais leve que atende)", ARMACAO_AUTOMATICA), *_opcoes([a.rotulo for a in tabelas[0].armacoes]))
    ps = DESCRICAO_LAJE_ALVEOLAR.propriedades
    return DescricaoObjeto("Laje", "laje_alveolar", (*ps[:-1], Propriedade(
        "nervura_armacao", "Armação", "Tabela do fabricante", ESCOLHA, opcoes=opcoes,
        ajuda="A armação do painel na tabela do fabricante. «Automática» escolhe a mais leve que atende e guarda o nome dela."), ps[-1]))

DESCRICAO_ABERTURA = DescricaoObjeto("Abertura", "abertura_laje", (
    Propriedade("nome", "Nome", "Identificação", TEXTO, botoes=BOTOES_TITULO),
    Propriedade("laje", "Laje", "Identificação", CALCULADO, calcular=lambda o: o.get("laje")),
    Propriedade("tipo", "Tipo", "Identificação", ESCOLHA, opcoes=_opcoes(el.TIPOS_ABERTURA),
                ajuda="<b>Shaft</b>: faixa maciça e nervuras em volta; tira os enchimentos da laje. <b>Furo em laje</b>: "
                      "passagem que não interfere na distribuição dos enchimentos."),
))


# P.6c7d e K.10a (pedidos de 13/11/2026): níveis vinculados a um pavimento (`estructo.modelo.niveis`). No painel, cada
# nível é o pavimento (ou "Sem vínculo", ou "Este pavimento") e o desnível, com a cota absoluta resultante só leitura.
SEM_VINCULO = "-"           # o nível não é vinculado: o campo derivado (DFS, H, desnível) é dado do usuário
ESTE_PAVIMENTO = ""         # NivelVinculado.pavimento None: o pavimento do próprio elemento
OPCOES_NIVEL = (("Sem vínculo", SEM_VINCULO), ("Este pavimento", ESTE_PAVIMENTO))
AJUDA_NIVEL_VINCULADO = ("Nível vinculado a um pavimento: a cota do pavimento menos o desnível (<b>positivo para "
                         "baixo</b>, como o DFS). Vinculado, o nível acompanha o pavimento quando a cota ou o pé-direito "
                         "mudam. <b>Sem vínculo</b>: vale o valor digitado (DFS, altura ou desnível). Pavimento que se "
                         "repete: a mesma ocorrência do elemento.")
DICA_DERIVADO = "Derivado do nível vinculado (grupo Níveis)"
DICA_SEM_VINCULO = "Escolha o pavimento do nível (Aplicar) para editar o desnível"


def _opcoes_nivel(edificio: Edificio | None) -> tuple[tuple[str, str], ...]:
    """K.10h: cada pavimento seguido dos seus níveis auxiliares («pav#n»)."""
    if edificio is None:
        return OPCOES_NIVEL
    saida = []
    for rotulo, ident in _plantas(edificio):
        saida.append((rotulo, ident))
        pav = next(p for p in edificio.pavimentos if p.id == ident)
        for aux in sorted(getattr(pav, "niveis_auxiliares", []) or [], key=lambda a: a.desnivel):
            saida.append((f"{rotulo} › {aux.nome or f'Auxiliar {aux.numero}'}", f"{ident}#{aux.numero}"))
    return OPCOES_NIVEL + tuple(saida)


def _propriedades_nivel(campo: str, rotulo: str) -> tuple[Propriedade, ...]:
    return (Propriedade(f"{campo}_pavimento", f"{rotulo}: pavimento", "Níveis", ESCOLHA, opcoes=OPCOES_NIVEL,
                        ajuda=AJUDA_NIVEL_VINCULADO),
            Propriedade(f"{campo}_desnivel", f"{rotulo}: desnível", "Níveis", NUMERO, grandeza="comprimento", casas=3,
                        ajuda=AJUDA_NIVEL_VINCULADO),
            Propriedade(f"{campo}_cota", f"{rotulo}: cota", "Níveis", CALCULADO,
                        calcular=lambda o, c=campo: o.get(f"{c}_cota")))


def com_pavimentos(descricao: DescricaoObjeto, edificio: Edificio | None) -> DescricaoObjeto:
    """A descrição com os pavimentos do edifício nas escolhas de nível (as opções dependem do edifício)."""
    from dataclasses import replace
    opcoes = _opcoes_nivel(edificio)
    return replace(descricao, propriedades=tuple(
        replace(p, opcoes=opcoes) if p.chave.startswith("nivel_") and p.chave.endswith("_pavimento") else p
        for p in descricao.propriedades))


def _texto_cotas(valores: list[float]) -> str:
    if not valores:
        return "—"
    ida = lambda v: f"{v:.3f}".replace(".", ",")      # noqa: E731
    if max(valores) - min(valores) <= 1e-6:
        return f"{ida(valores[0])} m"
    return f"{ida(valores[0])} m na ocorrência 1 (de {ida(min(valores))} a {ida(max(valores))} m em {len(valores)})"


class _ComNiveis:
    """Mistura dos adaptadores do muro e da escada (P.6c7d, K.10a): os campos do grupo Níveis vêm de `NivelVinculado`
    e voltam ao domínio como `NivelVinculado` (ou None); o campo derivado de um nível vinculado fica travado com o
    valor à vista."""
    NIVEIS: tuple[tuple[str, str, str], ...] = ()     # (campo do nível, campo derivado, chave da cota)
    obj: Any
    pavimento: Pavimento | None
    edificio: Edificio | None

    def _equivalente(self, campo: str) -> float:
        raise NotImplementedError

    def _cotas(self, chave: str) -> str:
        from estructo.modelo import niveis as nv
        if self.edificio is None or self.pavimento is None:
            return "—"
        try:
            n = nv.repeticoes(self.pavimento)
            return _texto_cotas([nv.cotas_na_ocorrencia(self.edificio, self.obj, self.pavimento.id, k)[chave]
                                 for k in range(1, n + 1)])
        except (ValueError, TypeError, AttributeError):
            return "—"

    def _ler_nivel(self, chave: str) -> Any:
        for campo, _derivado, chave_cota in self.NIVEIS:
            nivel = getattr(self.obj, campo)
            if chave == f"{campo}_pavimento":
                if nivel is not None and getattr(nivel, "auxiliar", None) is not None:      # K.10h
                    dono = nivel.pavimento or (self.pavimento.id if self.pavimento is not None else "")
                    return f"{dono}#{nivel.auxiliar}"
                return SEM_VINCULO if nivel is None else (nivel.pavimento or ESTE_PAVIMENTO)
            if chave == f"{campo}_desnivel":
                return self._equivalente(campo) if nivel is None else nivel.desnivel
            if chave == f"{campo}_cota":
                return self._cotas(chave_cota)
        return _NADA

    def bloqueados(self) -> dict[str, str]:
        saida = {}
        for campo, derivado, _c in self.NIVEIS:
            if getattr(self.obj, campo) is not None:
                saida[derivado] = DICA_DERIVADO
            else:
                saida[f"{campo}_desnivel"] = DICA_SEM_VINCULO
        return saida

    def _niveis_para_o_dominio(self, alteracoes: dict[str, Any]) -> dict[str, Any]:
        from estructo.modelo.niveis import NivelVinculado
        campos = dict(alteracoes)
        for campo, _derivado, _c in self.NIVEIS:
            kp, kd, kc = f"{campo}_pavimento", f"{campo}_desnivel", f"{campo}_cota"
            campos.pop(kc, None)
            if kp not in campos and kd not in campos:
                continue
            pav = campos.pop(kp, self._ler_nivel(kp))
            des = campos.pop(kd, self._ler_nivel(kd))
            if pav == SEM_VINCULO:
                campos[campo] = None
            else:
                pav, _sep, aux = str(pav or "").partition("#")             # K.10h: «pav#n» = nível auxiliar n
                campos[campo] = NivelVinculado(pav or None, float(des), int(aux) if aux else None)
        return campos


ACAO_APOIOS_ESCADA = "apoios_escada"
BOTOES_APOIOS_ESCADA = ((ACAO_APOIOS_ESCADA, "", "Apoios…"),)
AJUDA_APOIOS_ESCADA = ("Elementos em que a escada se apoia: viga, pilar, laje ou muro, no início (pé), no fim (topo) "
                       "ou num patamar, com ligação articulada (padrão) ou engastada. Apagar o elemento não apaga a "
                       "escada: o apoio fica com aviso na consistência.")


ESPELHO_DO_TIPO = ""          # K.10g: "Padrão do tipo" na escolha (None no domínio)
OPCOES_ESPELHO = (("Padrão do tipo", ESPELHO_DO_TIPO), ("Com espelho (maciços)", True), ("Sem espelho (placas)", False))
AJUDA_ESPELHO = ("Na espinha de peixe e no balanço: <b>sem espelho</b>, cada degrau é uma placa de espessura h solta "
                 "sobre a viga (padrão desses tipos); <b>com espelho</b>, um bloco maciço espelho × piso. Na lisa e na "
                 "plissada os degraus sempre têm espelho.")
AJUDA_POSICAO_DEGRAUS = ("Só no balanço: quanto o topo da viga passa acima do topo de cada degrau, no começo dele. A "
                         "viga acompanha os degraus; se a altura h não comporta espelho + esta folga + a espessura do "
                         "degrau (na vertical), ela é aumentada e o painel avisa.")


AJUDA_ESPESSURA_ESCADA = ("(padrão 12 cm). <b>Lisa</b>: do vértice do encontro da pisada com o espelho até a "
                          "face inferior, na perpendicular à laje. <b>Plissada</b>: a da laje dobrada. <b>Espinha de "
                          "peixe e balanço</b>: a do degrau (placa; com espelho o degrau é maciço).")
AJUDA_PATAMAR = ("Patamar no meio do lance (todos os tipos; na espinha e no balanço a viga fica reta sob "
                 "ele). <b>Altura</b> do piso acabado de partida até o "
                 "topo do patamar, no topo de um degrau (múltiplo do espelho); 0 = sem patamar. <b>Comprimento</b> ao "
                 "longo da linha de subida (os pisos ficam com o resto) e <b>espessura</b> da laje dele.")
AJUDA_DESNIVEL_VIGA_ESCADA = ("Só na espinha de peixe e no balanço: ajuste manual do topo da viga inclinada nesta "
                              "ponta, <b>positivo para baixo</b> (como o desnível das vigas); entre as pontas varia "
                              "linear. A altura vertical da viga não muda.")


# K.9b3 (D-113, D-115): escada no painel. A linha de subida é editada na planta; os desníveis do pé e do topo são em
# relação à cota da planta, positivos para baixo (como o DFS). Os campos calculados mostram o que a validação confere.
AJUDA_DESNIVEL_ESCADA = ("Desnível em relação à cota da planta, <b>positivo para baixo</b>. O topo no nível da planta "
                         "tem 0; o pé na planta de baixo tem a altura do lance de baixo.")
AJUDA_CAMADA_ESCADA = ("Regularização e revestimento (contrapiso, piso). O espelho e o piso do painel são os do degrau "
                       "<b>acabado</b>; o primeiro e o último espelho de concreto saem das camadas.")
AJUDA_TIPO_ESCADA = ("<b>Lisa</b>: laje inclinada com os degraus por cima. <b>Plissada</b>: laje dobrada de espessura "
                     "constante. <b>Espinha de peixe</b>: viga central inclinada com os degraus em balanço dos dois "
                     "lados. <b>Balanço</b>: viga lateral inclinada com os degraus em balanço de um lado (a torção da "
                     "viga chega às pontas). <b>Em L</b> e <b>em U</b>: dois lances e o patamar entre eles. "
                     "<b>Helicoidal</b>: laje em arco, engastada no pé e no topo. As três são calculadas em elementos "
                     "finitos e levam as reações aos apoios.")
AJUDA_GIRO_ESCADA = "Para que lado a escada vira, olhando do pé para onde ela parte."
AJUDA_LANCE1_ESCADA = ("Degraus até o patamar; o segundo lance fica com os outros. <b>0</b> = metade. O último degrau de "
                       "cada lance fica no nível do patamar ou da chegada.")
DESCRICAO_ESCADA = DescricaoObjeto("Escada", "escada", (
    Propriedade("nome", "Nome", "Identificação", TEXTO, botoes=BOTOES_TITULO),
    Propriedade("tipo", "Modelo", "Identificação", ESCOLHA, opcoes=_opcoes(el.TIPOS_ESCADA), ajuda=AJUDA_TIPO_ESCADA,
                figura="escada_tipos"),                          # K.9b6: esquema de cada tipo
    Propriedade("largura", "Largura", "Lance", NUMERO, grandeza="dimensao_secao", minimo=0.0, minimo_inclusivo=False,
                casas=1),
    Propriedade("espessura", "Espessura (h)", "Lance", NUMERO, grandeza="dimensao_secao",
                minimo=0.0, minimo_inclusivo=False, casas=1, ajuda=AJUDA_ESPESSURA_ESCADA),
    # K.9d4: em L, em U e helicoidal
    Propriedade("giro", "Vira para a", "Lance", ESCOLHA, opcoes=_opcoes(el.GIROS_ESCADA), ajuda=AJUDA_GIRO_ESCADA),
    Propriedade("degraus_lance1", "Degraus 1º lance", "Lance", NUMERO, grandeza="adimensional", minimo=0.0, casas=0,
                ajuda=AJUDA_LANCE1_ESCADA),
    Propriedade("vao_central", "Vão entre os lances", "Lance", NUMERO, grandeza="dimensao_secao", minimo=0.0, casas=1),
    Propriedade("raio", "Raio no eixo", "Lance", NUMERO, grandeza="comprimento", minimo=0.0, minimo_inclusivo=False,
                casas=3, ajuda="Raio em planta no meio da largura."),
    Propriedade("viga_b", "Viga da escada: b", "Lance", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                minimo_inclusivo=False, casas=1, ajuda="Só na espinha de peixe e no balanço."),
    Propriedade("viga_h", "Viga da escada: h", "Lance", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                minimo_inclusivo=False, casas=1, ajuda="Só na espinha de peixe e no balanço (perpendicular à rampa)."),
    Propriedade("lado_viga", "Lado da viga (balanço)", "Lance", ESCOLHA, opcoes=_opcoes(el.LADOS_VIGA_ESCADA),
                ajuda="Olhando do pé para o topo."),
    # K.10g: degraus com ou sem espelho; no balanço, posição dos degraus em relação à viga e altura usada da viga
    Propriedade("degraus_com_espelho", "Degraus", "Lance", ESCOLHA, opcoes=OPCOES_ESPELHO, ajuda=AJUDA_ESPELHO),
    Propriedade("posicao_degraus", "Topo da viga acima dos degraus (balanço)", "Lance", NUMERO,
                grandeza="dimensao_secao", minimo=0.0, casas=1, ajuda=AJUDA_POSICAO_DEGRAUS),
    # K.10m: pequenos ajustes manuais da viga inclinada nas pontas
    Propriedade("viga_desnivel_inicio", "Viga da escada: desnível no início", "Lance", NUMERO,
                grandeza="dimensao_secao", casas=1, ajuda=AJUDA_DESNIVEL_VIGA_ESCADA),
    Propriedade("viga_desnivel_fim", "Viga da escada: desnível no fim", "Lance", NUMERO,
                grandeza="dimensao_secao", casas=1, ajuda=AJUDA_DESNIVEL_VIGA_ESCADA),
    Propriedade("altura_viga_usada", "Viga da escada: h usado", "Lance", CALCULADO,
                calcular=lambda o: o.get("altura_viga_usada")),
    Propriedade("espelho", "Espelho", "Degraus", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                minimo_inclusivo=False, casas=2),
    Propriedade("piso", "Piso", "Degraus", NUMERO, grandeza="dimensao_secao", minimo=0.0, minimo_inclusivo=False,
                casas=2),
    Propriedade("ajuste_piso", "Piso de ajuste", "Degraus", ESCOLHA, opcoes=_opcoes(el.AJUSTES_PISO),
                ajuda="A sobra da linha de subida (L − (n − 2) × piso) vai para este piso; os outros ficam com o "
                      "piso informado."),
    Propriedade("piso_ajuste", "Piso de ajuste: largura", "Degraus", CALCULADO, calcular=lambda o: o.get("piso_ajuste")),
    Propriedade("espelhos", "Espelhos", "Degraus", CALCULADO, calcular=lambda o: o.get("espelhos")),
    # K.10n: patamar no lance (altura 0 = sem patamar)
    Propriedade("patamar_altura", "Patamar: altura", "Patamar", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                casas=1, ajuda=AJUDA_PATAMAR),
    Propriedade("patamar_comprimento", "Patamar: comprimento", "Patamar", NUMERO, grandeza="dimensao_secao",
                minimo=0.0, minimo_inclusivo=False, casas=1, ajuda=AJUDA_PATAMAR),
    Propriedade("patamar_espessura", "Patamar: espessura da laje", "Patamar", NUMERO, grandeza="dimensao_secao",
                minimo=0.0, minimo_inclusivo=False, casas=1, ajuda=AJUDA_PATAMAR),
    Propriedade("desnivel_inicio", "Desnível do pé", "Níveis", NUMERO, grandeza="dimensao_secao", casas=1,
                ajuda=AJUDA_DESNIVEL_ESCADA),
    Propriedade("desnivel_fim", "Desnível do topo", "Níveis", NUMERO, grandeza="dimensao_secao", casas=1,
                ajuda=AJUDA_DESNIVEL_ESCADA),
    Propriedade("comprimento", "Linha de subida", "Níveis", CALCULADO, calcular=lambda o: o.get("comprimento")),
    *_propriedades_nivel("nivel_inicio", "Nasce em"),           # K.10a
    *_propriedades_nivel("nivel_fim", "Morre em"),
    # K.10b: apoios (elemento, tipo, extremo e ligação) na tabela do botão "Apoios…"
    Propriedade("apoios", "Apoios", "Apoios", CALCULADO, calcular=lambda o: o.get("resumo_apoios"),
                ajuda=AJUDA_APOIOS_ESCADA, botoes=BOTOES_APOIOS_ESCADA),
    # K.9b4 (D-116): espelho e piso acabados; camadas e os espelhos de concreto que saem delas
    Propriedade("camada_degraus", "Camada sobre os degraus", "Camadas", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                casas=1, ajuda=AJUDA_CAMADA_ESCADA),
    Propriedade("camada_pe", "Camada no piso de partida", "Camadas", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                casas=1, ajuda=AJUDA_CAMADA_ESCADA),
    Propriedade("camada_topo", "Camada no piso de chegada", "Camadas", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                casas=1, ajuda=AJUDA_CAMADA_ESCADA),
    Propriedade("primeiro_concreto", "1.º espelho de concreto", "Camadas", CALCULADO,
                calcular=lambda o: o.get("primeiro_concreto")),
    Propriedade("ultimo_concreto", "Último espelho de concreto", "Camadas", CALCULADO,
                calcular=lambda o: o.get("ultimo_concreto")),
))


def resumo_apoios(escada: el.Escada, edificio: Edificio | None) -> str:
    """K.10b: o texto do grupo Apoios ("Sem apoios"; "V1 (Viga, Início, Articulada); L2 (Laje, Fim, Engastada)")."""
    if not escada.apoios:
        return "Sem apoios"
    from estructo.modelo import comandos as cm
    partes = []
    for a in escada.apoios:
        try:
            nome = cm.localizar(edificio, a.elemento_id)[3].nome if edificio is not None else a.elemento_id
        except cm.ComandoRecusado:
            nome = "(apagado)"
        partes.append(f"{nome} ({a.tipo}, {a.extremo}, {a.ligacao})")
    return "; ".join(partes)


CAMPOS_VIGA_ESCADA = ("viga_b", "viga_h", "viga_desnivel_inicio", "viga_desnivel_fim", "degraus_com_espelho")
CAMPOS_SO_BALANCO = ("lado_viga", "posicao_degraus")
# K.9d4: o que cada escada que muda de direção não usa, e o que só ela usa
CAMPOS_SO_RETAS = ("ajuste_piso", "piso_ajuste", "patamar_altura", "patamar_espessura", "camada_degraus", "camada_pe",
                   "camada_topo", "primeiro_concreto", "ultimo_concreto")
CAMPOS_DO_GIRO = {"Em L": {"giro", "degraus_lance1"}, "Em U": {"giro", "degraus_lance1", "vao_central", "patamar_comprimento"},
                  "Helicoidal": {"giro", "raio"}}
DICA_SO_COM_VIGA = "Só na espinha de peixe e no balanço: troque o modelo e aplique para editar."
DICA_SO_BALANCO = "Só na escada em balanço: troque o modelo e aplique para editar."


class AtributosEscada(_ComNiveis):
    """K.9b3: adaptador do painel da escada. A janela aplica pelo comando de domínio `alterar` (diferença, validação e
    desfazer do H.2; o caminho do MCP, PLANEJAMENTO 10.1), uma ação só no Ctrl+Z. K.10: níveis vinculados e apoios."""
    tipo_titulo = "Escada"
    dominio = True
    NIVEIS = (("nivel_inicio", "desnivel_inicio", "inicio"), ("nivel_fim", "desnivel_fim", "fim"))

    def __init__(self, escada: el.Escada, pavimento: Pavimento | None = None, edificio: Edificio | None = None) -> None:
        self.obj, self.pavimento, self.edificio = escada, pavimento, edificio

    def _equivalente(self, campo: str) -> float:
        return float(self.obj.desnivel_inicio if campo == "nivel_inicio" else self.obj.desnivel_fim)

    def bloqueados(self) -> dict[str, str]:
        """K.9b6: além dos níveis, os campos da viga só valem na espinha de peixe e no balanço, e o lado da viga e a
        posição dos degraus só no balanço (valor à vista, campo desligado, com o motivo)."""
        from estructo.modelo import escadas as esc
        saida = super().bloqueados()
        try:
            tipo = esc.tipo(self.obj)
        except (TypeError, ValueError):
            return saida
        if tipo not in ("Espinha de peixe", "Balanço"):
            saida.update(dict.fromkeys(CAMPOS_VIGA_ESCADA, DICA_SO_COM_VIGA))
        if tipo != "Balanço":
            saida.update(dict.fromkeys(CAMPOS_SO_BALANCO, DICA_SO_BALANCO))
        return saida

    @staticmethod
    def ocultos_para(valores: dict[str, Any]) -> set[str]:
        """AB.6: a viga da escada só aparece na espinha de peixe e no balanço, e o lado e a posição dos degraus só no
        balanço, conforme o Modelo escolhido na tela."""
        tipo = valores.get("tipo")
        if not isinstance(tipo, str):
            return set()
        ocultos: set[str] = set()
        if tipo not in ("Espinha de peixe", "Balanço"):
            ocultos.update(CAMPOS_VIGA_ESCADA, ("altura_viga_usada",))
        if tipo != "Balanço":
            ocultos.update(CAMPOS_SO_BALANCO)
        gira = CAMPOS_DO_GIRO.get(tipo)                                  # K.9d4
        ocultos |= {"giro", "degraus_lance1", "vao_central", "raio"} - (gira or set())
        if gira is not None:
            # a camada de piso que ficou da escada reta aparece até ser zerada: com ela a escada não vale
            ocultos.update(c for c in CAMPOS_SO_RETAS if not (c.startswith("camada_") and valores.get(c)))
            if "patamar_comprimento" not in gira:
                ocultos.add("patamar_comprimento")
        return ocultos

    def titulos_em_uso(self) -> list[str]:
        return [x.nome for x in self.pavimento.escadas] if self.pavimento else [self.obj.nome]

    def get(self, chave: str, padrao: Any = None) -> Any:
        from estructo.modelo import escadas as esc
        lido = self._ler_nivel(chave)
        if lido is not _NADA:
            return lido
        if chave == "resumo_apoios":
            return resumo_apoios(self.obj, self.edificio)
        if chave == "espelhos":
            try:
                return str(esc.numero_de_espelhos(self.obj))
            except (TypeError, ValueError, ZeroDivisionError):
                return "—"
        if chave == "comprimento":
            return f"{esc.comprimento(self.obj):.2f} m".replace(".", ",")
        if chave == "patamar_altura" and self.obj.patamar_altura is None:
            return 0.0                                                  # K.10n: 0 = sem patamar
        if chave == "piso_ajuste":                                      # K.10l
            try:
                a = esc.ajuste_do_piso(self.obj)
            except (TypeError, ValueError, ZeroDivisionError):
                return "—"
            return "sem ajuste (pisos iguais)" if a is None else f"{a * 100:.1f} cm".replace(".", ",")
        if chave == "degraus_com_espelho" and self.obj.degraus_com_espelho is None:
            return ESPELHO_DO_TIPO                                      # K.10g: "Padrão do tipo"
        if chave == "altura_viga_usada":
            try:
                if esc.tipo(self.obj) not in ("Espinha de peixe", "Balanço"):
                    return "—"
                h = esc.altura_da_viga(self.obj)
            except (TypeError, ValueError, ZeroDivisionError):
                return "—"
            texto = f"{h * 100:.1f} cm".replace(".", ",")
            return texto + (" (aumentada para os degraus)" if h > float(self.obj.viga_h) + 1e-9 else "")
        if chave in ("primeiro_concreto", "ultimo_concreto"):
            try:
                lista = esc.espelhos_de_concreto(self.obj)
            except (TypeError, ValueError, ZeroDivisionError):
                return "—"
            valor = (lista[0] if chave == "primeiro_concreto" else lista[-1]) if lista else None
            return "—" if valor is None else f"{valor * 100:.1f} cm".replace(".", ",")
        return getattr(self.obj, chave, padrao)

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    def campos_do_dominio(self, alteracoes: dict[str, Any]) -> dict[str, Any]:
        campos = self._niveis_para_o_dominio({k: v for k, v in alteracoes.items() if k not in (
            "espelhos", "comprimento", "primeiro_concreto", "ultimo_concreto", "resumo_apoios", "altura_viga_usada",
            "piso_ajuste")})
        if "degraus_lance1" in campos:
            campos["degraus_lance1"] = int(round(campos["degraus_lance1"] or 0))      # K.9d4: a tela devolve número real
        if "patamar_altura" in campos and not campos["patamar_altura"]:
            campos["patamar_altura"] = None                              # K.10n: 0 = sem patamar
        if campos.get("degraus_com_espelho") == ESPELHO_DO_TIPO:
            campos["degraus_com_espelho"] = None                         # K.10g: volta ao padrão do tipo
        return campos


# VI.10e7 (24/12/2026): a rampa (laje com desnível por vértice). Os níveis são os da escada; o painel vale também para a rampa
# importada, que chega sem nível vinculado
AJUDA_DESNIVEL_RAMPA = ("Desnível em relação à cota da planta, <b>positivo para baixo</b>. Mudar o pé ou o topo inclina a rampa "
                        "inteira; o contorno em planta não muda.")
AJUDA_APOIO_RAMPA = ("<b>Patamar ou viga</b>: a ponta liga-se ao que houver no nível dela. <b>Apoio em linha</b>: a ponta apoia numa "
                     "linha, sem viga desenhada, e metade da carga da rampa vai ao pavimento da cota dela.")
OPCOES_APOIO_RAMPA = (("Patamar ou viga", False), ("Apoio em linha", True))
DESCRICAO_RAMPA = DescricaoObjeto("Rampa", "rampa", (
    Propriedade("nome", "Nome", "Identificação", TEXTO, botoes=BOTOES_TITULO),
    Propriedade("espessura", "Espessura (h)", "Seção", NUMERO, grandeza="dimensao_secao", minimo=0.0, minimo_inclusivo=False,
                casas=1),
    Propriedade("inclinacao", "Inclinação", "Rampa", CALCULADO, calcular=lambda o: o.get("inclinacao")),
    Propriedade("comprimento", "Comprimento", "Rampa", CALCULADO, calcular=lambda o: o.get("comprimento"),
                ajuda="Entre o pé e o topo, em planta."),
    Propriedade("apoio_pe", "Apoio do pé", "Rampa", ESCOLHA, opcoes=OPCOES_APOIO_RAMPA, ajuda=AJUDA_APOIO_RAMPA),
    Propriedade("apoio_topo", "Apoio do topo", "Rampa", ESCOLHA, opcoes=OPCOES_APOIO_RAMPA, ajuda=AJUDA_APOIO_RAMPA),
    Propriedade("desnivel_inicio", "Desnível do pé", "Níveis", NUMERO, grandeza="dimensao_secao", casas=1, ajuda=AJUDA_DESNIVEL_RAMPA),
    Propriedade("desnivel_fim", "Desnível do topo", "Níveis", NUMERO, grandeza="dimensao_secao", casas=1, ajuda=AJUDA_DESNIVEL_RAMPA),
    *_propriedades_nivel("nivel_inicio", "Pé"),
    *_propriedades_nivel("nivel_fim", "Topo"),
))


def e_rampa(laje: el.Laje) -> bool:
    """A laje maciça em rampa tem painel próprio; a nervurada em rampa fica no da fôrma."""
    from estructo.modelo.rampas_lancamento import em_rampa
    return laje.nervura is None and em_rampa(laje)


class AtributosRampa(_ComNiveis):
    """VI.10e7: adaptador do painel da rampa; aplica pelo comando de domínio, como a escada."""
    tipo_titulo = "Laje"
    dominio = True
    lista = "lajes"
    NIVEIS = (("nivel_inicio", "desnivel_inicio", "inicio"), ("nivel_fim", "desnivel_fim", "fim"))

    def __init__(self, laje: el.Laje, pavimento: Pavimento | None = None, edificio: Edificio | None = None) -> None:
        self.obj, self.pavimento, self.edificio = laje, pavimento, edificio

    def _equivalente(self, campo: str) -> float:
        return float(max(self.obj.rampa) if campo == "nivel_inicio" else min(self.obj.rampa))

    def titulos_em_uso(self) -> list[str]:
        return [x.nome for x in self.pavimento.lajes] if self.pavimento else [self.obj.nome]

    def get(self, chave: str, padrao: Any = None) -> Any:
        from estructo.modelo.rampas_lancamento import comprimento
        lido = self._ler_nivel(chave)
        if lido is not _NADA:
            return lido
        if chave in ("desnivel_inicio", "desnivel_fim"):
            return self._equivalente(chave.replace("des", ""))
        if chave in ("apoio_pe", "apoio_topo"):
            return bool((list(self.obj.rampa_apoiada or ()) + [False, False])[chave == "apoio_topo"])
        if chave in ("inclinacao", "comprimento"):
            comp = comprimento(self.obj)
            if comp <= 0:
                return "—"
            texto = f"{comp:.2f} m" if chave == "comprimento" else \
                f"{(max(self.obj.rampa) - min(self.obj.rampa)) / comp * 100:.1f} %"
            return texto.replace(".", ",")
        return getattr(self.obj, chave, padrao)

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    def campos_do_dominio(self, alteracoes: dict[str, Any]) -> dict[str, Any]:
        from estructo.modelo.rampas_lancamento import novos_desniveis
        campos = self._niveis_para_o_dominio({k: v for k, v in alteracoes.items() if k not in ("inclinacao", "comprimento")})
        d_pe, d_topo = campos.pop("desnivel_inicio", None), campos.pop("desnivel_fim", None)
        if d_pe is not None or d_topo is not None:
            campos["rampa"] = novos_desniveis(self.obj, max(self.obj.rampa) if d_pe is None else float(d_pe),
                                              min(self.obj.rampa) if d_topo is None else float(d_topo))
        apoios = {k: campos.pop(k) for k in ("apoio_pe", "apoio_topo") if k in campos}
        if apoios:
            campos["rampa_apoiada"] = [bool(apoios.get("apoio_pe", self.get("apoio_pe"))),
                                       bool(apoios.get("apoio_topo", self.get("apoio_topo")))]
        return campos


# P.6c2 (D-158): muro de arrimo em L no painel. A linha é editada na planta; a seção aqui. As medidas da seção seguem a
# figura de ajuda (a convenção do MuroCalc: x para o aterro, origem na borda externa da base). P.6c3a (D-270): as
# armaduras não são dado do modelador; o detalhamento sai do dimensionamento no processamento (P.6c8).
AJUDA_SECAO_MURO = ("Seção em L do muro (convenção do MuroCalc). <b>H</b> altura total, <b>B</b> largura da base, "
                    "<b>h</b> altura da base, <b>a</b> ponta (da borda externa à face livre), <b>t topo</b> e "
                    "<b>t pé</b> espessuras do fuste (diferentes: fuste trapezoidal). L-EXT (divisa) não tem talão.")


AJUDA_INTEGRADO_MURO = ("Sim: o muro entra no pórtico e na grelha do edifício e recebe os esforços das vigas, pilares e "
                        "lajes apoiados nele (contenção de subsolo, garagem). Não: o muro é dimensionado isolado, sem "
                        "afetar o pórtico.")

# P.6c7: solo e empuxo do muro, sobreposição do edifício (Dados do edifício › Empuxo); vazio = o do edifício
AJUDA_EMPUXO_MURO = ("Solo do aterro e sobrecarga deste muro. <b>Vazio</b> = o valor do edifício (Dados do edifício, aba "
                     "Empuxo); preencha só o que difere. O empuxo é um caso permanente e a sobrecarga um caso variável, "
                     "montados pela Análise.")
AJUDA_FUNDACAO_MURO = ("Solo de fundação, para a estabilidade do muro: <b>σadm</b> do solo sob a base e o "
                       "<b>φ'</b> do solo de fundação, com o atrito na base tg(2/3·φ') (Das, cap. 8, como o MuroCalc). "
                       "Sem padrão no edifício: vazio = a informar, e o dimensionamento recusa o muro.")
AJUDA_ATERRO_MURO = ("Para a estabilidade e o dimensionamento do muro (motor do MuroCalc): <b>β</b> do "
                     "terrapleno (0 = horizontal; até o φ' do aterro); <b>solo à frente</b>, do fundo da base, com os "
                     "parâmetros do aterro; <b>passivo</b> desse solo no deslizamento (reduzido por 2,0); "
                     "<b>drenagem eficaz</b> (padrão Sim): sem ela o aterro é calculado saturado; "
                     "<b>camadas</b> do aterro, de cima para baixo (vazio = homogêneo).")
METODO_DO_EDIFICIO = ""      # o "Do edifício" da escolha do método (None no domínio)
FUNDACAO_DIRETA, FUNDACAO_ESTACAS = "Direta", "Estacas"
AJUDA_ESTACAS_MURO = ("Muro sobre duas linhas de estacas (binário), a 10 cm + Ø/2 das bordas da base, calculado como no "
                      "MuroCalc: reações das estacas, bloco (biela e tirante ou flexão, punção e viga longitudinal) e "
                      "o arranjo do escritório (U sobre as estacas, estribo entre elas). As <b>capacidades "
                      "admissíveis</b> vêm do projeto geotécnico (NBR 6122:2022); vazio = estaca não verificada. A "
                      "tração admissível é 70 % da compressão. σadm e φ' da base não entram.")
CAMPOS_ESTACA = dict(estaca_tipo="tipo", estaca_diametro="diametro", estaca_espacamento="espacamento",
                     estaca_comprimento="comprimento", estaca_compressao="compressao", estaca_horizontal="horizontal")
# P.6c7b: etapas construtivas (D-193 item 5); a tabela abre no botão "Etapas…" (estructo_ui/janelas/etapas_muro.py)
AJUDA_ETAPAS_MURO = ("Etapas da obra deste muro. Por padrão a laje trava o topo; marque a etapa em que ela ainda não "
                     "trava (cortina em balanço antes da laje): a Análise calcula essa etapa com o muro em balanço e "
                     "usa a envoltória. Sem etapas, vale uma etapa única, travada.")
ACAO_ETAPAS_MURO = "etapas_muro"
BOTOES_ETAPAS_MURO = ((ACAO_ETAPAS_MURO, "", "Etapas…"),)   # ícone vazio: o botão mostra o texto
ACAO_CAMADAS_MURO = "camadas_muro"                               # P.6c8c2: a tabela abre em janelas/camadas_muro.py
BOTOES_CAMADAS_MURO = ((ACAO_CAMADAS_MURO, "", "Camadas…"),)
_ANGULO_MAXIMO = math.radians(49.9)   # φ' < 50°, a faixa do domínio (`empuxo.PHI_MAXIMO`, a do MuroCalc)


def _sobreposicao(chave: str, rotulo: str, grandeza: str, casas: int = 2, minimo: float | None = 0.0,
                  minimo_inclusivo: bool = True, maximo: float | None = None, grupo: str = "Solo e empuxo",
                  ajuda: str = AJUDA_EMPUXO_MURO) -> Propriedade:
    return Propriedade(chave, rotulo, grupo, NUMERO, grandeza=grandeza, minimo=minimo, minimo_inclusivo=minimo_inclusivo,
                       maximo=maximo, casas=casas, obrigatorio=False, ajuda=ajuda)


def _medida(chave: str, rotulo: str, grupo: str = "Seção", **k) -> Propriedade:
    return Propriedade(chave, rotulo, grupo, NUMERO, grandeza="dimensao_secao", minimo=0.0,
                       minimo_inclusivo=False, casas=1, **k)


DESCRICAO_MURO = DescricaoObjeto("Muro", "muro_arrimo", (
    Propriedade("nome", "Nome", "Identificação", TEXTO, botoes=BOTOES_TITULO),
    Propriedade("tipologia", "Tipologia", "Seção", ESCOLHA,
                opcoes=(("L-INT (com talão)", "L-INT"), ("L-EXT (divisa, sem talão)", "L-EXT")),
                ajuda=AJUDA_SECAO_MURO, figura="muro_secao"),
    Propriedade("lado_aterro", "Lado do aterro", "Seção", ESCOLHA,
                opcoes=(("À esquerda da linha", "Esquerdo"), ("À direita da linha", "Direito")),
                ajuda="Lado do aterro em relação ao sentido da linha de lançamento (do primeiro ao último ponto)."),
    _medida("altura", "Altura total (H)", ajuda=AJUDA_SECAO_MURO, figura="muro_secao"),
    _medida("espessura_topo", "Espessura no topo (t topo)"),
    _medida("espessura_base", "Espessura no pé (t pé)"),
    _medida("altura_base", "Altura da base (h)"),
    _medida("largura_base", "Largura da base (B)"),
    Propriedade("ponta", "Ponta (a)", "Seção", NUMERO, grandeza="dimensao_secao", minimo=0.0, casas=1),
    Propriedade("talao", "Talão", "Seção", CALCULADO, calcular=lambda o: o.get("talao")),
    Propriedade("dfs", "DFS (desnível do topo)", "Seção", NUMERO, grandeza="dimensao_secao", casas=1,
                ajuda=AJUDA_DESNIVEL, figura="desnivel"),
    # P.6c7d: topo do fuste e fundo da base (cota de assentamento, sem o dente) vinculados a um pavimento
    *_propriedades_nivel("nivel_topo", "Topo"),
    *_propriedades_nivel("nivel_base", "Base (fundo)"),
    Propriedade("integrado", "Integrado ao pórtico", "Análise", ESCOLHA, opcoes=SIM_NAO, ajuda=AJUDA_INTEGRADO_MURO),
    Propriedade("dente", "Dente", "Dente", ESCOLHA, opcoes=SIM_NAO),
    _medida("dente_largura", "Largura do dente", "Dente"),
    _medida("dente_altura", "Altura do dente", "Dente"),
    Propriedade("dente_posicao", "Posição do dente (da borda externa)", "Dente", NUMERO, grandeza="dimensao_secao",
                minimo=0.0, casas=1),
    Propriedade("metodo", "Método do empuxo", "Solo e empuxo", ESCOLHA,
                opcoes=(("Do edifício", METODO_DO_EDIFICIO), ("Rankine", "Rankine"), ("Coulomb", "Coulomb")),
                ajuda=AJUDA_EMPUXO_MURO),
    _sobreposicao("gama", "γ (peso específico natural)", "peso_especifico", minimo_inclusivo=False),
    _sobreposicao("gama_sat", "γsat (peso específico saturado)", "peso_especifico", minimo_inclusivo=False),
    _sobreposicao("phi", "φ' (ângulo de atrito efetivo)", "angulo", casas=1, maximo=_ANGULO_MAXIMO),
    _sobreposicao("coesao", "c' (coesão efetiva)", "pressao"),
    _sobreposicao("delta", "δ (atrito muro-solo, só no Coulomb)", "angulo", casas=1, maximo=_ANGULO_MAXIMO),
    _sobreposicao("sobrecarga", "q (sobrecarga no aterro)", "pressao"),
    _sobreposicao("nivel_agua", "Nível d'água (cota)", "comprimento", casas=3, minimo=None),
    _sobreposicao("tensao_admissivel", "σadm do solo de fundação", "pressao", minimo_inclusivo=False,
                  grupo="Solo de fundação", ajuda=AJUDA_FUNDACAO_MURO),
    _sobreposicao("atrito_base", "φ' do solo de fundação (atrito na base)", "angulo", casas=1, maximo=_ANGULO_MAXIMO,
                  grupo="Solo de fundação", ajuda=AJUDA_FUNDACAO_MURO),
    # P.6c10 (17/11/2026): fundação em estacas em binário, calculada pelo motor do MuroCalc (estacas e bloco)
    Propriedade("fundacao", "Fundação", "Fundação", ESCOLHA, opcoes=(("Direta (sapata corrida)", FUNDACAO_DIRETA),
                                                                     ("Estacas em binário", FUNDACAO_ESTACAS)),
                ajuda=AJUDA_ESTACAS_MURO),
    Propriedade("estaca_tipo", "Tipo de estaca", "Fundação", ESCOLHA,
                opcoes=tuple((t, t) for t in muros_mod.TIPOS_ESTACA_MURO), ajuda=AJUDA_ESTACAS_MURO),
    _medida("estaca_diametro", "Ø da estaca", "Fundação", ajuda=AJUDA_ESTACAS_MURO),
    Propriedade("estaca_espacamento", "Espaçamento das estacas", "Fundação", NUMERO, grandeza="comprimento",
                minimo=0.0, minimo_inclusivo=False, casas=2, ajuda=AJUDA_ESTACAS_MURO),
    Propriedade("estaca_comprimento", "Comprimento da estaca", "Fundação", NUMERO, grandeza="comprimento",
                minimo=0.0, minimo_inclusivo=False, casas=2, ajuda=AJUDA_ESTACAS_MURO),
    Propriedade("estaca_compressao", "Compressão admissível por estaca", "Fundação", NUMERO, grandeza="forca",
                minimo=0.0, minimo_inclusivo=False, casas=1, obrigatorio=False, ajuda=AJUDA_ESTACAS_MURO),
    Propriedade("estaca_horizontal", "Horizontal admissível por estaca", "Fundação", NUMERO, grandeza="forca",
                minimo=0.0, casas=1, obrigatorio=False, ajuda=AJUDA_ESTACAS_MURO),
    Propriedade("inclinacao_aterro", "β (inclinação do aterro)", "Aterro, frente e drenagem", NUMERO, grandeza="angulo",
                minimo=0.0, maximo=_ANGULO_MAXIMO, casas=1, ajuda=AJUDA_ATERRO_MURO),
    Propriedade("solo_frente", "Solo à frente (altura do fundo da base)", "Aterro, frente e drenagem", NUMERO,
                grandeza="comprimento", minimo=0.0, casas=2, ajuda=AJUDA_ATERRO_MURO),
    Propriedade("passivo", "Passivo do solo à frente", "Aterro, frente e drenagem", ESCOLHA, opcoes=SIM_NAO,
                ajuda=AJUDA_ATERRO_MURO),
    Propriedade("drenagem_eficaz", "Drenagem eficaz (dreno, barbacãs)", "Aterro, frente e drenagem", ESCOLHA,
                opcoes=SIM_NAO, ajuda=AJUDA_ATERRO_MURO),
    Propriedade("camadas", "Camadas do aterro", "Aterro, frente e drenagem", CALCULADO,
                calcular=lambda o: o.get("resumo_camadas"), ajuda=AJUDA_ATERRO_MURO, botoes=BOTOES_CAMADAS_MURO),
    Propriedade("etapas", "Etapas", "Etapas construtivas", CALCULADO, calcular=lambda o: o.get("resumo_etapas"),
                ajuda=AJUDA_ETAPAS_MURO, botoes=BOTOES_ETAPAS_MURO),
    Propriedade("area", "Área da seção", "Quantidades", CALCULADO, calcular=lambda o: o.get("area")),
    Propriedade("comprimento", "Comprimento", "Quantidades", CALCULADO, calcular=lambda o: o.get("comprimento")),
    Propriedade("volume", "Volume de concreto", "Quantidades", CALCULADO, calcular=lambda o: o.get("volume")),
))

CALCULADOS_MURO = ("talao", "area", "comprimento", "volume", "resumo_etapas", "resumo_camadas")


def resumo_etapas(etapas) -> str:
    """P.6c7b: o texto do grupo Etapas construtivas ("Única, travada pela laje"; "3 etapas, 1 em balanço")."""
    if not etapas:
        return "Única, travada pela laje"
    soltas = sum(1 for e in etapas if not getattr(e, "travado_pela_laje", True))
    n = len(etapas)
    texto = f"{n} etapa{'s' if n > 1 else ''}"
    return texto + (f", {soltas} em balanço" if soltas else ", todas travadas pela laje")


class AtributosMuro(_ComNiveis):
    """P.6c2: adaptador do painel do muro. A janela aplica pelo comando de domínio `alterar` (diferença, validação e
    desfazer do H.2; o caminho do MCP, PLANEJAMENTO 10.1). Sem arranjo de armaduras (P.6c3a, D-270). P.6c7d: níveis do
    topo e da base vinculados (o desnível equivalente sem vínculo: o DFS no topo, DFS + H na base)."""
    tipo_titulo = "Muro"
    dominio = True
    NIVEIS = (("nivel_topo", "dfs", "topo"), ("nivel_base", "altura", "base"))

    def __init__(self, muro, pavimento: Pavimento | None = None, edificio: Edificio | None = None) -> None:
        self.obj, self.pavimento, self.edificio = muro, pavimento, edificio

    def _equivalente(self, campo: str) -> float:
        dfs = float(self.obj.dfs)
        return dfs if campo == "nivel_topo" else round(dfs + float(self.obj.altura), 9)

    def titulos_em_uso(self) -> list[str]:
        return [x.nome for x in self.pavimento.muros] if self.pavimento else [self.obj.nome]

    @staticmethod
    def _m2(v: float, un: str) -> str:
        return f"{v:.3f} {un}".replace(".", ",")

    def get(self, chave: str, padrao: Any = None) -> Any:
        m = self.obj
        lido = self._ler_nivel(chave)
        if lido is not _NADA:
            return lido
        try:
            if chave == "talao":
                return f"{m.talao * 100:.1f} cm".replace(".", ",")      # em cm, como as medidas da seção
            if chave == "area":
                return self._m2(muros_mod.area_secao(m), "m²/m")
            if chave == "comprimento":
                return f"{muros_mod.comprimento(m):.2f} m".replace(".", ",")
            if chave == "volume":
                return self._m2(muros_mod.volume(m), "m³") if not muros_mod.validar_muro(m, "muro") else "—"
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            return "—"
        if chave == "resumo_etapas":
            return resumo_etapas(m.etapas)                              # P.6c7b
        if chave == "resumo_camadas":                                   # P.6c8c2
            n = len(m.camadas)
            return "Homogêneo" if not n else f"{n} camada{'s' if n > 1 else ''}"
        if chave == "metodo" and m.metodo is None:
            return METODO_DO_EDIFICIO                                   # P.6c7: a opção "Do edifício"
        if chave == "fundacao":                                         # P.6c10
            return FUNDACAO_DIRETA if m.estacas is None else FUNDACAO_ESTACAS
        if chave in CAMPOS_ESTACA:
            return getattr(m.estacas or muros_mod.EstacasMuro(), CAMPOS_ESTACA[chave])
        return getattr(m, chave, padrao)

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    def campos_do_dominio(self, alteracoes: dict[str, Any]) -> dict[str, Any]:
        campos = self._niveis_para_o_dominio({k: v for k, v in alteracoes.items() if k not in CALCULADOS_MURO})
        if campos.get("metodo") == METODO_DO_EDIFICIO:
            campos["metodo"] = None                                      # P.6c7: volta a herdar do edifício
        # P.6c10: os campos da estaca viram o `EstacasMuro` do muro; «Direta» tira as estacas
        estaca = {CAMPOS_ESTACA[k]: campos.pop(k) for k in list(campos) if k in CAMPOS_ESTACA}
        fundacao = campos.pop("fundacao", None)
        atual = self.obj.estacas
        if fundacao == FUNDACAO_DIRETA:
            campos["estacas"] = None
        elif fundacao == FUNDACAO_ESTACAS or (estaca and atual is not None):
            import dataclasses
            campos["estacas"] = dataclasses.replace(atual or muros_mod.EstacasMuro(), **estaca)
        return campos


# P.6h1 e P.17f: cortina de estacas no painel (as convenções do MuroCalc, `murocalc/cortina`, só leitura)
AJUDA_CORTINA = ("Cortina de estacas moldadas in loco com viga de coroamento (convenção do MuroCalc). <b>Espaçada</b>: "
                 "s &gt; D; <b>justaposta</b>: s ≥ D; <b>secante</b>: sobreposição (D + Dp)/2 − s &gt; 0 e 2·s ≥ máx(D, "
                 "Dp), com a secundária (armada, Ø D) e a primária (Ø Dp). Em cada trecho o espaçamento real é o "
                 "comprimento dividido pelo número de vãos, com estaca nas pontas. <b>H</b>: altura da escavação, do "
                 "topo do terreno contido ao fundo.")
# P.6h6 (D-683): o furo das camadas do solo da cortina
ACAO_SONDAGEM_CORTINA = "sondagem_cortina"
BOTOES_SONDAGEM_CORTINA = ((ACAO_SONDAGEM_CORTINA, "", "Escolher a sondagem…"),)
AJUDA_SONDAGEM_CORTINA = ("Camadas do solo pela sondagem SPT do modelo: γ por Godoy (1972) e φ' = √(20·N) + 15° por "
                          "Teixeira (1996) nas areias e siltes arenosos; as argilas, os siltes argilosos e as camadas sem "
                          "NSPT usam o γ, φ' e c' do empuxo da cortina. Sem escolha, vale o furo mais próximo da linha. "
                          "O NA é o da cortina; sem ele, o do furo (furo sem NA e não seco: na superfície). Sem "
                          "sondagem no modelo, o solo homogêneo do empuxo.")
# P.6h8 (D-686): as linhas de tirantes da cortina; a tabela abre em janelas/tirantes_cortina.py
ACAO_TIRANTES_CORTINA = "tirantes_cortina"
BOTOES_TIRANTES_CORTINA = ((ACAO_TIRANTES_CORTINA, "", "Tirantes…"),)
AJUDA_TIRANTES_CORTINA = ("Linhas de tirantes da cortina (NBR 5629:2018), uma por nível: profundidade abaixo do topo do "
                          "terreno contido, inclinação, espaçamento, trechos livre e ancorado, aço e pré-carga. As fases "
                          "da escavação saem no cálculo: escava até a folga abaixo de cada linha (critério), instala e "
                          "desce. Sem linhas, a cortina é em balanço. Com lajes de subsolo travando, na fase final "
                          "ficam as lajes e só os tirantes permanentes.")
# P.6h9: a janela de análise da cortina (diagramas de empuxo, esforços, deslocamento e reações por fase)
ACAO_ANALISE_CORTINA = "analise_cortina"
BOTOES_ANALISE_CORTINA = ((ACAO_ANALISE_CORTINA, "", "Análise…"),)
AJUDA_ANALISE_CORTINA = ("Abre a janela de análise da cortina, no estilo do visualizador do pórtico: só a cortina, com "
                         "os diagramas de empuxo, momento, cortante e deslocamento de cada fase (ou a envoltória das "
                         "fases), os apoios com as reações e a tabela dos valores. Resultados do motor do MuroCalc, por "
                         "estaca e característicos. A situação mostra se a cortina passa (todas as verificações do "
                         "motor atendem), passa com ressalvas (aviso ou verificação não feita) ou não passa, pelo último "
                         "cálculo desta sessão; muda a cortina, calcule de novo.")
AJUDA_TIPOLOGIA_CORTINA = AJUDA_CORTINA + " Trocar a tipologia põe o espaçamento inicial dela (MuroCalc)."
DESCRICAO_CORTINA = DescricaoObjeto("Cortina de estacas", "cortina_estacas", (
    Propriedade("nome", "Nome", "Identificação", TEXTO, botoes=BOTOES_TITULO),
    Propriedade("tipologia", "Tipologia", "Estacas", ESCOLHA,
                opcoes=tuple((t, t) for t in cortinas_mod.TIPOLOGIAS_CORTINA), ajuda=AJUDA_TIPOLOGIA_CORTINA),
    Propriedade("lado_contido", "Lado do solo contido", "Estacas", ESCOLHA,
                opcoes=(("À esquerda da linha", "Esquerdo"), ("À direita da linha", "Direito")),
                ajuda="Lado do solo contido em relação ao sentido da linha (do primeiro ao último ponto); o outro "
                      "lado é a escavação."),
    Propriedade("tipo_estaca", "Tipo de estaca", "Estacas", ESCOLHA,
                opcoes=tuple((t, t) for t in cortinas_mod.TIPOS_ESTACA_CORTINA)),
    _medida("diametro", "Ø da estaca (D)", "Estacas", ajuda=AJUDA_CORTINA),
    Propriedade("diametro_primaria", "Ø da primária (Dp, só secante)", "Estacas", NUMERO, grandeza="dimensao_secao",
                minimo=0.0, minimo_inclusivo=False, casas=1, obrigatorio=False, ajuda=AJUDA_CORTINA),
    Propriedade("espacamento", "Espaçamento máximo (s, eixo a eixo)", "Estacas", NUMERO, grandeza="comprimento",
                minimo=0.0, minimo_inclusivo=False, casas=2, ajuda=AJUDA_CORTINA),
    Propriedade("estacas", "Estacas", "Estacas", CALCULADO, calcular=lambda o: o.get("estacas")),
    _medida("largura_viga", "Largura da viga de coroamento (b)", "Viga de coroamento"),
    _medida("altura_viga", "Altura da viga de coroamento (h)", "Viga de coroamento"),
    Propriedade("altura_escavacao", "Altura da escavação (H)", "Níveis", NUMERO, grandeza="comprimento", minimo=0.0,
                minimo_inclusivo=False, casas=2, ajuda=AJUDA_CORTINA),
    Propriedade("dfs", "DFS (desnível do topo)", "Níveis", NUMERO, grandeza="dimensao_secao", casas=1,
                ajuda=AJUDA_DESNIVEL, figura="desnivel"),
    *_propriedades_nivel("nivel_topo", "Topo"),
    *_propriedades_nivel("nivel_escavacao", "Fundo da escavação"),
    Propriedade("integrado", "Integrada ao pórtico", "Análise", ESCOLHA, opcoes=SIM_NAO, ajuda=AJUDA_INTEGRADO_MURO),
    Propriedade("resumo_analise", "Situação (passa?)", "Análise", CALCULADO,
                calcular=lambda o: o.get("resumo_analise"), ajuda=AJUDA_ANALISE_CORTINA,
                botoes=BOTOES_ANALISE_CORTINA),
    Propriedade("resumo_tirantes", "Linhas de tirantes", "Tirantes", CALCULADO,
                calcular=lambda o: o.get("resumo_tirantes"), ajuda=AJUDA_TIRANTES_CORTINA,
                botoes=BOTOES_TIRANTES_CORTINA),
    Propriedade("metodo", "Método do empuxo", "Solo e empuxo", ESCOLHA,
                opcoes=(("Do edifício", METODO_DO_EDIFICIO), ("Rankine", "Rankine"), ("Coulomb", "Coulomb")),
                ajuda=AJUDA_EMPUXO_MURO),
    Propriedade("sondagem_furo", "Sondagem (camadas do solo)", "Solo e empuxo", CALCULADO,
                calcular=lambda o: o.get("sondagem_furo"), ajuda=AJUDA_SONDAGEM_CORTINA, botoes=BOTOES_SONDAGEM_CORTINA),
    _sobreposicao("gama", "γ (peso específico natural)", "peso_especifico", minimo_inclusivo=False),
    _sobreposicao("gama_sat", "γsat (peso específico saturado)", "peso_especifico", minimo_inclusivo=False),
    _sobreposicao("phi", "φ' (ângulo de atrito efetivo)", "angulo", casas=1, maximo=_ANGULO_MAXIMO),
    _sobreposicao("coesao", "c' (coesão efetiva)", "pressao"),
    _sobreposicao("sobrecarga", "q (sobrecarga no terreno contido)", "pressao"),
    _sobreposicao("nivel_agua", "NA do lado contido (cota)", "comprimento", casas=3, minimo=None),
    _sobreposicao("nivel_agua_escavado", "NA do lado escavado (cota)", "comprimento", casas=3, minimo=None),
    Propriedade("comprimento", "Comprimento", "Quantidades", CALCULADO, calcular=lambda o: o.get("comprimento")),
))
CALCULADOS_CORTINA = ("estacas", "comprimento", "sondagem_furo", "resumo_tirantes", "resumo_analise")


class AtributosCortina(_ComNiveis):
    """P.6h1: adaptador do painel da cortina; aplica pelo comando de domínio `alterar` (diferença e desfazer). Trocar a
    tipologia ou o diâmetro põe o espaçamento inicial da tipologia e a viga acompanha a estaca (b = D + 0,20, nunca
    reduzida), como as regras de coerência do MuroCalc (`cortina/entradas.py`, D-112 e D-78 do app)."""
    tipo_titulo = "CortinaEstacas"
    dominio = True
    lista = "cortinas"
    NIVEIS = (("nivel_topo", "dfs", "topo"), ("nivel_escavacao", "altura_escavacao", "base"))

    def __init__(self, cortina, pavimento: Pavimento | None = None, edificio: Edificio | None = None) -> None:
        self.obj, self.pavimento, self.edificio = cortina, pavimento, edificio

    def _equivalente(self, campo: str) -> float:
        dfs = float(self.obj.dfs)
        return dfs if campo == "nivel_topo" else round(dfs + float(self.obj.altura_escavacao), 9)

    def titulos_em_uso(self) -> list[str]:
        return [x.nome for x in self.pavimento.cortinas] if self.pavimento else [self.obj.nome]

    def get(self, chave: str, padrao: Any = None) -> Any:
        c = self.obj
        lido = self._ler_nivel(chave)
        if lido is not _NADA:
            return lido
        try:
            if chave == "comprimento":
                return f"{cortinas_mod.comprimento(c):.2f} m".replace(".", ",")
            if chave == "sondagem_furo":
                return self._texto_sondagem()
            if chave == "resumo_analise":                               # P.6h9; P.6h9c: o veredito
                from estructo_ui.janelas import veredito_cortina as jvr
                v = jvr.ultimo(c)
                if v is None:
                    return "Não calculada (Análise… calcula)"
                n = f" ({len(v.falhas)} de {v.total})" if v.falhas else ""
                return f"{v.rotulo}{n}"
            if chave == "resumo_tirantes":                              # P.6h8 (D-686)
                n = len(c.linhas_tirante)
                if not n:
                    return "Nenhuma (em balanço)"
                zs = "; ".join(f"{x.z:.2f}".replace(".", ",") for x in sorted(c.linhas_tirante, key=lambda x: x.z))
                return f"{n} linha{'s' if n > 1 else ''} (z = {zs} m)"
            if chave == "estacas":
                if cortinas_mod.validar_cortina(c, "cortina"):
                    return "—"
                est = cortinas_mod.estacas_em_planta(c)
                primarias = sum(not e["armada"] for e in est)
                return f"{len(est)}" + (f" ({len(est) - primarias} secundárias, {primarias} primárias)"
                                        if primarias else "")
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            return "—"
        if chave == "metodo" and c.metodo is None:
            return METODO_DO_EDIFICIO
        return getattr(c, chave, padrao)

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    def _texto_sondagem(self) -> str:
        from estructo.fundacoes.cortinas.sondagem import furo_da_cortina
        if self.edificio is None:
            return "—"
        try:
            achado = furo_da_cortina(self.edificio, self.obj)
        except ValueError:
            return "Sondagem escolhida não existe mais"
        if achado is None:
            return "Nenhuma (solo homogêneo do empuxo)"
        return f"{achado[0].nome} ({'escolhida' if self.obj.sondagem else 'a mais próxima'})"

    def campos_do_dominio(self, alteracoes: dict[str, Any]) -> dict[str, Any]:
        campos = self._niveis_para_o_dominio({k: v for k, v in alteracoes.items() if k not in CALCULADOS_CORTINA})
        if campos.get("metodo") == METODO_DO_EDIFICIO:
            campos["metodo"] = None
        c = self.obj
        tipologia = campos.get("tipologia", c.tipologia)
        d = campos.get("diametro", c.diametro)
        dp = campos.get("diametro_primaria", c.diametro_primaria) if tipologia == "Secante" else None
        if ("tipologia" in campos and campos["tipologia"] != c.tipologia) and "espacamento" not in campos:
            campos["espacamento"] = cortinas_mod.s_inicial(tipologia, d, dp)
        if {"diametro", "diametro_primaria"} & set(campos):
            b = cortinas_mod.largura_viga_inicial(d, dp)
            if b > campos.get("largura_viga", c.largura_viga) + 1e-9:
                campos["largura_viga"] = b                              # a viga nunca é reduzida (D-78 do MuroCalc)
        return campos


# P.17f: sondagem SPT no painel; o boletim (NSPT, camadas, NA) abre em janelas/sondagem.py pelo botão
ACAO_DADOS_SONDAGEM = "dados_sondagem"
BOTOES_DADOS_SONDAGEM = ((ACAO_DADOS_SONDAGEM, "", "Dados do furo…"),)
AJUDA_SONDAGEM = ("Furo de sondagem SPT (NBR 6484). Os dados do boletim (NSPT por metro, camadas com o tipo de solo e o "
                  "NA) entram em «Dados do furo…», digitados ou lidos do laudo em PDF, no mesmo formato do FundaCalc e "
                  "do SapataCalc. Cota da boca vazia = a cota da planta.")
DESCRICAO_SONDAGEM = DescricaoObjeto("Sondagem", "sondagem", (
    Propriedade("nome", "Nome", "Identificação", TEXTO),
    Propriedade("x", "Posição x", "Posição", NUMERO, grandeza="comprimento", casas=3),
    Propriedade("y", "Posição y", "Posição", NUMERO, grandeza="comprimento", casas=3),
    Propriedade("cota_boca", "Cota da boca do furo", "Posição", NUMERO, grandeza="comprimento", casas=3,
                obrigatorio=False, ajuda=AJUDA_SONDAGEM),
    Propriedade("resumo", "Boletim", "Furo", CALCULADO, calcular=lambda o: o.get("resumo"), ajuda=AJUDA_SONDAGEM,
                botoes=BOTOES_DADOS_SONDAGEM),
    Propriedade("profundidade", "Profundidade", "Furo", CALCULADO, calcular=lambda o: o.get("profundidade")),
    Propriedade("na", "Nível d'água", "Furo", CALCULADO, calcular=lambda o: o.get("na")),
    Propriedade("fonte", "Fonte (laudo)", "Furo", CALCULADO, calcular=lambda o: o.get("fonte")),
))
CALCULADOS_SONDAGEM = ("resumo", "profundidade", "na", "fonte")


class AtributosSondagem:
    """P.17f: adaptador do painel da sondagem; aplica pelo comando de domínio `alterar` (diferença e desfazer)."""
    tipo_titulo = "Sondagem"
    dominio = True
    lista = "sondagens"

    def __init__(self, sondagem, pavimento: Pavimento | None = None, edificio: Edificio | None = None) -> None:
        self.obj, self.pavimento, self.edificio = sondagem, pavimento, edificio

    def titulos_em_uso(self) -> list[str]:
        return [x.nome for x in self.pavimento.sondagens] if self.pavimento else [self.obj.nome]

    def get(self, chave: str, padrao: Any = None) -> Any:
        from estructo.modelo import sondagens as sg
        s = self.obj
        if chave == "resumo":
            n, c = sum(v is not None for _z, v in s.nspt), len(s.camadas)
            return "Sem dados" if not (n or c) else f"{n} NSPT, {c} camada{'s' if c != 1 else ''}"
        if chave == "profundidade":
            return f"{sg.profundidade(s):.2f} m".replace(".", ",")
        if chave == "na":
            return ("Seco" if s.seco else "Não informado") if s.nivel_agua is None else \
                f"{s.nivel_agua:.2f} m de profundidade".replace(".", ",")
        if chave == "fonte":
            return s.fonte or "—"
        return getattr(s, chave, padrao)

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    def campos_do_dominio(self, alteracoes: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in alteracoes.items() if k not in CALCULADOS_SONDAGEM}


# P.14b: cubeta (ou bloco de enchimento) no painel: o centro na planta e a medida que fica (0 = peça inteira); a fôrma
# e a laje só para ler. A alteração vai pelo comando de domínio `enchimentos.alterar_cubetas` (diferença e desfazer).
AJUDA_MEDIDA_CUBETA = ("Largura média que fica da peça, nos eixos da fôrma (x ao longo das vigotas). <b>0</b> é a peça "
                       "inteira; um valor menor é a peça cortada (recorte junto de viga, pilar ou abertura).")
DESCRICAO_CUBETA = DescricaoObjeto("Cubeta", "cubeta", (
    Propriedade("nome", "Nome", "Identificação", CALCULADO, calcular=lambda o: o.get("nome")),
    Propriedade("laje", "Laje", "Identificação", CALCULADO, calcular=lambda o: o.get("laje")),
    Propriedade("forma", "Fôrma", "Identificação", CALCULADO, calcular=lambda o: o.get("forma")),
    Propriedade("x", "Centro x", "Posição", NUMERO, grandeza="comprimento", casas=3),
    Propriedade("y", "Centro y", "Posição", NUMERO, grandeza="comprimento", casas=3),
    Propriedade("medida_x", "Medida em x da fôrma", "Tamanho", NUMERO, grandeza="dimensao_secao", minimo=0.0, casas=1,
                ajuda=AJUDA_MEDIDA_CUBETA),
    Propriedade("medida_y", "Medida em y da fôrma", "Tamanho", NUMERO, grandeza="dimensao_secao", minimo=0.0, casas=1,
                ajuda=AJUDA_MEDIDA_CUBETA),
    Propriedade("pegada", "Pegada em planta", "Tamanho", CALCULADO, calcular=lambda o: o.get("pegada")),
))


class AtributosCubeta:
    """P.14b: um vazio da laje no painel; não escreve no modelo (o comando de domínio escreve, `comando`)."""
    tipo_titulo = "Cubeta"
    dominio = True

    def __init__(self, laje: el.Laje, indice: int) -> None:
        self.laje, self.indice = laje, indice

    @property
    def ident(self) -> str:
        from estructo.modelo.enchimentos import id_da_cubeta
        return id_da_cubeta(self.laje.id, self.indice)

    def titulos_em_uso(self) -> list[str]:
        return []

    def get(self, chave: str, padrao: Any = None) -> Any:
        from estructo.modelo.enchimentos import contorno_da_cubeta
        n = self.laje.nervura
        v = n.vazios[self.indice]
        if chave == "nome":
            return f"{self.laje.nome}-C{self.indice + 1}"
        if chave == "laje":
            return self.laje.nome
        if chave == "forma":
            return n.forma.nome
        if chave in ("x", "y"):
            return v.centro[0 if chave == "x" else 1]
        if chave in ("medida_x", "medida_y"):
            return getattr(v, chave)
        if chave == "pegada":
            c = contorno_da_cubeta(n.forma, 0.0, v)
            return f"{(c[1][0] - c[0][0]) * 100:.1f} × {(c[2][1] - c[1][1]) * 100:.1f} cm".replace(".", ",")
        return padrao

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    def __setitem__(self, chave: str, valor: Any) -> None:
        raise TypeError("a cubeta muda pelo comando de domínio (enchimentos.alterar_cubetas)")

    @staticmethod
    def comando(edificio, objetos, alteracoes: dict[str, Any]):
        from estructo.modelo.enchimentos import alterar_cubetas
        campos = {k: alteracoes[k] for k in ("x", "y", "medida_x", "medida_y") if k in alteracoes}
        return alterar_cubetas(edificio, [o.ident for o in objetos], **campos) if campos else None


# Pedido do Eng. Rodrigo (13/12/2026; rodada no TQS V26 de 12/12, «Trecho 3» do Modelador): o clique na face ou na
# seção de um vão escolhe só o trecho da viga, e o painel altera só ele. A alteração vai pelo comando de domínio
# `trechos_viga.alterar_trecho_viga` (diferença e desfazer); a viga inteira continua no clique do título.
DESCRICAO_TRECHO_VIGA = DescricaoObjeto("Vão de viga", "viga", (
    Propriedade("viga", "Viga", "Identificação", CALCULADO, calcular=lambda o: o.get("viga")),
    Propriedade("trecho", "Vão", "Identificação", CALCULADO, calcular=lambda o: o.get("trecho")),
    Propriedade("comprimento", "Comprimento do vão", "Identificação", CALCULADO,
                calcular=lambda o: o.get("comprimento")),
    Propriedade("b", "Largura", "Seção do vão", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                minimo_inclusivo=False, casas=1),
    Propriedade("h", "Altura", "Seção do vão", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                minimo_inclusivo=False, casas=1),
    Propriedade("dfs", "DFS (desnível do topo)", "Seção do vão", NUMERO, grandeza="dimensao_secao", casas=1,
                ajuda=AJUDA_DESNIVEL, figura="desnivel"),
    Propriedade("exc", "Excentricidade", "Seção do vão", NUMERO, grandeza="dimensao_secao", casas=1),
))


class AtributosTrechoViga:
    """Um vão da viga (entre apoios) no painel; não escreve no modelo (o comando de domínio escreve, `comando`)."""
    tipo_titulo = "Vão de viga"
    dominio = True

    def __init__(self, edificio, viga: el.Viga, indice: int) -> None:
        self.edificio, self.viga, self.indice = edificio, viga, indice

    @property
    def ident(self) -> str:
        return self.viga.id

    @property
    def nome(self) -> str:
        return f"{self.viga.nome} · vão {self.indice + 1}"

    def titulos_em_uso(self) -> list[str]:
        return []

    def get(self, chave: str, padrao: Any = None) -> Any:
        from estructo.modelo import trechos_viga as tv
        if chave == "viga":
            return self.viga.nome
        if chave == "trecho":
            return f"{self.indice + 1} de {len(tv.vaos_da_viga(self.edificio, self.viga))}"
        if chave == "comprimento":
            s0, s1 = tv.vaos_da_viga(self.edificio, self.viga)[self.indice]
            return f"{(s1 - s0) * 100:.1f} cm".replace(".", ",")
        if chave in tv.CAMPOS_TRECHO:
            return tv.secao_do_vao(self.edificio, self.viga, self.indice)[chave]
        return padrao

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    def __setitem__(self, chave: str, valor: Any) -> None:
        raise TypeError("o vão muda pelo comando de domínio (trechos_viga.alterar_vao_viga)")

    @staticmethod
    def comando(edificio, objetos, alteracoes: dict[str, Any]):
        from estructo.modelo.trechos_viga import CAMPOS_TRECHO, alterar_vao_viga
        campos = {k: alteracoes[k] for k in CAMPOS_TRECHO if k in alteracoes}
        o = objetos[0]
        return alterar_vao_viga(edificio, o.viga.id, o.indice, **campos) if campos else None


# P.6i3b: sapata e viga alavanca no painel. A base muda por B e L (o modo "dimensões" da janela, com o lado da divisa
# mantido); tipo, abas e lado ficam na janela do lançamento (dois cliques). Tudo pelo comando `alterar`.
AJUDA_FOLGA_SAPATA = ("Da face dos pilares à borda da plataforma do topo, na sapata chanfrada (padrão 5 cm, o "
                      "mínimo construtivo).")
DESCRICAO_SAPATA = DescricaoObjeto("Sapata", "sapata", (
    Propriedade("nome", "Nome", "Identificação", TEXTO, botoes=BOTOES_TITULO),
    Propriedade("tipo", "Tipo", "Identificação", CALCULADO, calcular=lambda o: o.get("tipo"),
                ajuda="Tipo, abas e lado da divisa mudam na janela da sapata (dois cliques na planta)."),
    Propriedade("pilares", "Pilares", "Identificação", CALCULADO, calcular=lambda o: o.get("pilares")),
    Propriedade("b", "B (x local)", "Base", NUMERO, grandeza="dimensao_secao", minimo=0.0, minimo_inclusivo=False,
                casas=1),
    Propriedade("l", "L (y local)", "Base", NUMERO, grandeza="dimensao_secao", minimo=0.0, minimo_inclusivo=False,
                casas=1),
    Propriedade("altura", "h1 (centro)", "Altura", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                minimo_inclusivo=False, casas=1),
    Propriedade("altura_borda", "h0 (borda)", "Altura", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                minimo_inclusivo=False, casas=1, ajuda="Igual a h1: sapata reta."),
    Propriedade("folga", "Folga da plataforma", "Altura", NUMERO, grandeza="dimensao_secao", minimo=0.0, casas=1,
                ajuda=AJUDA_FOLGA_SAPATA),
    Propriedade("desnivel_topo", "DFS (desnível do topo)", "Altura", NUMERO, grandeza="dimensao_secao", casas=1,
                ajuda=AJUDA_DESNIVEL, figura="desnivel"),
    Propriedade("tensao_admissivel", "σadm (tensão admissível)", "Solo", NUMERO, grandeza="pressao", minimo=0.0,
                minimo_inclusivo=False, casas=1, obrigatorio=False,
                ajuda="Tensão admissível do solo na cota de apoio (NBR 6122:2022, 7.6.2). Vazio: pressão não "
                      "verificada (aviso SAP-03)."),
    Propriedade("profundidade", "Df (profundidade de apoio)", "Solo", NUMERO, grandeza="comprimento", minimo=0.0,
                casas=3, obrigatorio=False,
                ajuda="Do terreno à base da sapata: dá o reaterro sobre as abas na pressão no solo."),
    Propriedade("vigas", "Vigas de rigidez", "Altura", CALCULADO, calcular=lambda o: o.get("vigas"), ajuda="Em Fundações › Vigas de rigidez."),
    Propriedade("volume", "Volume de concreto", "Quantidades", CALCULADO, calcular=lambda o: o.get("volume")),
))
CALCULADOS_SAPATA = ("tipo", "pilares", "vigas", "volume")
GEOMETRIA_SAPATA = ("b", "l", "altura", "altura_borda", "folga")


class AtributosSapata:
    """P.6i3b: adaptador do painel da sapata; escreve só pelo comando de domínio `alterar` (`campos_do_dominio`)."""
    tipo_titulo = "Sapata"
    dominio = True
    lista = "sapatas"

    def __init__(self, sapata, pavimento: Pavimento | None = None, edificio: Edificio | None = None) -> None:
        self.obj, self.pavimento, self.edificio = sapata, pavimento, edificio

    def titulos_em_uso(self) -> list[str]:
        return [x.nome for x in self.pavimento.sapatas] if self.pavimento else [self.obj.nome]

    def get(self, chave: str, padrao: Any = None) -> Any:
        from estructo.modelo import sapatas as sp
        s = self.obj
        if chave in ("b", "l"):
            us, vs = [q[0] for q in s.contorno], [q[1] for q in s.contorno]
            return (max(us) - min(us)) if chave == "b" else (max(vs) - min(vs))
        if chave == "pilares":
            nomes = {p.id: p.nome for p in (pilares_da_fundacao(self.edificio) if self.edificio else ())}
            return ", ".join(nomes.get(i, i) for i in s.pilares) or "—"
        if chave == "vigas":
            return ", ".join(f"{v.nome} {100 * v.b:.0f}×{100 * v.h:.0f}" for v in s.vigas_rigidez) or "—"
        if chave == "volume":
            try:
                return f"{sp.volume_da_sapata(self.edificio, self.pavimento.id, s):.3f} m³".replace(".", ",")
            except (TypeError, ValueError, ZeroDivisionError, IndexError, AttributeError):
                return "—"
        return getattr(s, chave, padrao)

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    def campos_do_dominio(self, alteracoes: dict[str, Any]) -> dict[str, Any]:
        from estructo.modelo import sapatas as sp
        campos = {k: v for k, v in alteracoes.items() if k not in CALCULADOS_SAPATA and k not in GEOMETRIA_SAPATA}
        geometria = {k: alteracoes[k] for k in GEOMETRIA_SAPATA if k in alteracoes}
        if geometria:
            valores = sp.parametros_da_sapata(self.edificio, self.pavimento.id, self.obj)
            if "b" in geometria or "l" in geometria:
                valores["modo"] = "dimensoes"
            novos = sp.campos_redimensionados(self.edificio, self.pavimento.id, self.obj, valores | geometria)
            if "b" not in geometria and "l" not in geometria:
                novos.pop("contorno")                   # só altura ou folga: a base fica como está (mesmo descentrada)
                novos.pop("lado_divisa", None)
            campos |= novos
        return campos


DESCRICAO_VIGA_ALAVANCA = DescricaoObjeto("Viga alavanca", "viga_alavanca", (
    Propriedade("nome", "Nome", "Identificação", TEXTO, botoes=BOTOES_TITULO),
    Propriedade("ligacao", "Liga", "Identificação", CALCULADO, calcular=lambda o: o.get("ligacao")),
    Propriedade("b", "Largura b", "Seção", NUMERO, grandeza="dimensao_secao", minimo=0.0, minimo_inclusivo=False,
                casas=1),
    Propriedade("h", "Altura h", "Seção", NUMERO, grandeza="dimensao_secao", minimo=0.0, minimo_inclusivo=False,
                casas=1),
    Propriedade("desnivel_topo", "DFS (desnível do topo)", "Seção", NUMERO, grandeza="dimensao_secao", casas=1,
                ajuda=AJUDA_DESNIVEL, figura="desnivel"),
    Propriedade("comprimento", "Comprimento (eixo)", "Quantidades", CALCULADO, calcular=lambda o: o.get("comprimento")),
))


class AtributosVigaAlavanca(AtributosSapata):
    """P.6i3b: adaptador do painel da viga alavanca (b, h e DFS pelo `alterar`)."""
    tipo_titulo = "VigaAlavanca"
    lista = "vigas_alavanca"

    def titulos_em_uso(self) -> list[str]:
        return [x.nome for x in self.pavimento.vigas_alavanca] if self.pavimento else [self.obj.nome]

    def get(self, chave: str, padrao: Any = None) -> Any:
        from estructo.modelo import sapatas as sp
        va = self.obj
        if chave == "ligacao":
            nomes = {x.id: x.nome for x in (*(self.edificio.pilares if self.edificio else ()),
                                            *(self.pavimento.sapatas if self.pavimento else ()))}
            return f"{nomes.get(va.sapata_divisa, '?')} → {nomes.get(va.equilibrio, '?')}"
        if chave == "comprimento":
            try:
                (ax, ay), (bx, by) = sp.eixo_da_viga_alavanca(self.edificio, self.pavimento, va)
            except (TypeError, ValueError, ZeroDivisionError, IndexError, AttributeError):
                return "—"
            return f"{math.hypot(bx - ax, by - ay):.2f} m".replace(".", ",")
        return getattr(va, chave, padrao)

    def campos_do_dominio(self, alteracoes: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in alteracoes.items() if k not in ("ligacao", "comprimento")}


# SE.6b1: tubulão no painel, pelo comando `alterar`
def _tubulao(o):
    from estructo.modelo.tubuloes import geometria
    try:
        return geometria(o.obj)
    except (TypeError, ValueError):
        return None


def _do_tubulao(campo: str, casas: int, sufixo: str):
    def ler(o):
        t = _tubulao(o)
        return "—" if t is None else f"{getattr(t, campo):.{casas}f}{sufixo}".replace(".", ",")
    return ler


DESCRICAO_TUBULAO = DescricaoObjeto("Tubulão", "tubulao", (
    Propriedade("nome", "Nome", "Identificação", TEXTO, botoes=BOTOES_TITULO),
    Propriedade("pilares", "Pilares", "Identificação", CALCULADO, calcular=lambda o: o.get("pilares")),
    Propriedade("fuste", "Fuste (diâmetro)", "Geometria", NUMERO, grandeza="dimensao_secao", minimo=0.0, minimo_inclusivo=False, casas=1),
    Propriedade("base", "Base (diâmetro)", "Geometria", NUMERO, grandeza="dimensao_secao", minimo=0.0, minimo_inclusivo=False, casas=1),
    Propriedade("comprimento", "Comprimento", "Geometria", NUMERO, grandeza="comprimento", minimo=0.0, minimo_inclusivo=False, casas=2,
                ajuda="Do topo do fuste ao fundo da base."),
    Propriedade("altura_base", "Altura da base", "Geometria", NUMERO, grandeza="dimensao_secao", minimo=0.0, minimo_inclusivo=False, casas=1,
                ajuda="Do início do alargamento ao fundo, com o rodapé."),
    Propriedade("rodape", "Rodapé", "Geometria", NUMERO, grandeza="dimensao_secao", minimo=0.0, casas=1),
    Propriedade("beta", "Ângulo β da base", "Geometria", CALCULADO, calcular=_do_tubulao("beta", 1, "°"),
                ajuda="Pelo menos 60° (NBR 6122:2022, 8.2.3.6.1)."),
    Propriedade("desnivel_topo", "DFS (desnível do topo)", "Geometria", NUMERO, grandeza="dimensao_secao", casas=1, ajuda=AJUDA_DESNIVEL,
                figura="desnivel"),
    Propriedade("escavacao", "Escavação", "Solo", ESCOLHA, opcoes=_opcoes(("Manual", "Mecânica"))),
    Propriedade("tensao_admissivel", "σadm (tensão admissível)", "Solo", NUMERO, grandeza="pressao", minimo=0.0, minimo_inclusivo=False,
                casas=1, obrigatorio=False, ajuda="Na cota da base. Vazio: pela sondagem."),
    Propriedade("volume", "Volume de concreto", "Quantidades", CALCULADO, calcular=_do_tubulao("volume", 3, " m³")),
))


class AtributosTubulao(AtributosSapata):
    tipo_titulo = "Tubulao"
    lista = "tubuloes"

    def titulos_em_uso(self) -> list[str]:
        return [x.nome for x in self.pavimento.tubuloes] if self.pavimento else [self.obj.nome]

    def get(self, chave: str, padrao: Any = None) -> Any:
        if chave == "pilares":
            nomes = {p.id: p.nome for p in (pilares_da_fundacao(self.edificio) if self.edificio else ())}
            return ", ".join(nomes.get(i, i) for i in self.obj.pilares) or "—"
        return getattr(self.obj, chave, padrao)

    def campos_do_dominio(self, alteracoes: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in alteracoes.items() if k not in ("pilares", "beta", "volume")}


# J.3b: furo em viga no painel (medidas em cm, como a seção; a posição ao longo da viga em m)
DESCRICAO_FURO_VIGA = DescricaoObjeto("Furo em viga", "furo_viga", (
    Propriedade("nome", "Nome", "Identificação", TEXTO),
    Propriedade("viga", "Viga", "Identificação", CALCULADO, calcular=lambda o: o.get("viga")),
    Propriedade("titulo", "Título na planta", "Identificação", CALCULADO, calcular=lambda o: o.get("titulo")),
    Propriedade("formato", "Formato", "Furo", ESCOLHA, opcoes=_opcoes(el.FORMATOS_FURO)),
    Propriedade("largura", "Largura (ou diâmetro)", "Furo", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                minimo_inclusivo=False, casas=1),
    Propriedade("altura", "Altura", "Furo", NUMERO, grandeza="dimensao_secao", minimo=0.0, minimo_inclusivo=False,
                casas=1),
    Propriedade("referencia", "Referência", "Posição", ESCOLHA, opcoes=_opcoes(el.REFERENCIAS_FURO)),
    Propriedade("distancia", "Distância da referência (H)", "Posição", NUMERO, grandeza="dimensao_secao", casas=1),
    Propriedade("posicao", "Posição ao longo da viga", "Posição", NUMERO, grandeza="comprimento", minimo=0.0,
                casas=2),
    Propriedade("chamada", "Linha de chamada", "Título", ESCOLHA, opcoes=(("Sim", True), ("Não", False))),
))


# P.12e1c: consolo no painel; as medidas da família mudam na janela «Famílias de consolos» ou nos dois cliques
def descricao_consolo(adaptadores) -> DescricaoObjeto:
    edificio = adaptadores[0].edificio
    familias = tuple((f"{f.nome} ({f.titulo()})", f.id) for f in edificio.familias_consolo) if edificio else ()
    no_pilar = {a.no_pilar for a in adaptadores}
    lugar = ()
    if no_pilar == {True}:
        lugar = (Propriedade("afastamento", "Afastamento do centro do pilar", "Posição", NUMERO, grandeza="dimensao_secao", casas=1),)
    elif no_pilar == {False}:
        lugar = (Propriedade("posicao", "Posição ao longo da viga", "Posição", NUMERO, grandeza="comprimento", minimo=0.0, casas=2),
                 Propriedade("lado", "Lado da viga", "Posição", ESCOLHA, opcoes=_opcoes(_LADOS_CONSOLO)))
    return DescricaoObjeto("Consolo", "consolo_lancar", (
        Propriedade("nome", "Nome", "Identificação", TEXTO),
        Propriedade("dono", "Pilar ou viga", "Identificação", CALCULADO, calcular=lambda o: o.get("dono")),
        Propriedade("familia_id", "Família", "Consolo", ESCOLHA, opcoes=familias,
                    ajuda="Largura × comprimento × altura na ponta / na face, em cm. As medidas mudam em «Famílias de consolos»."),
        Propriedade("rebaixo", "Topo abaixo do nível", "Posição", NUMERO, grandeza="dimensao_secao", casas=1,
                    ajuda="Do nível da planta ao topo do concreto do consolo, positivo para baixo. O aparelho de apoio fica "
                          "acima dele."),
        *lugar))


# J.3h: textos e símbolos da planta no painel Propriedades. O texto de várias linhas aparece com " | " entre as
# linhas (o campo do painel é de uma linha só).
SEPARADOR_LINHAS = " | "
CORES_NOTA = (("Amarelo", "#FFF176"), ("Laranja", "#FFD180"), ("Verde", "#B9F6CA"), ("Azul", "#80D8FF"),
              ("Rosa", "#FF8A80"), ("Lilás", "#E1BEE7"), ("Cinza", "#E0E0E0"))
_NOME = Propriedade("nome", "Nome", "Identificação", TEXTO)
_TEXTO = Propriedade("texto", "Texto", "Texto", TEXTO, obrigatorio=False)
_ALTURA = Propriedade("altura_texto", "Altura do texto (mm no papel)", "Texto", NUMERO, grandeza="adimensional",
                      minimo=0.0, minimo_inclusivo=False, casas=1)
_ANGULO = Propriedade("angulo", "Ângulo", "Texto", NUMERO, grandeza="angulo", casas=1)
# pedido de 10/11/2026 04h59: estilo da letra, margem e borda da caixa
_SIM_NAO = (("Não", False), ("Sim", True))
_LETRA = (Propriedade("fonte", "Fonte", "Letra", ESCOLHA, opcoes=_opcoes(el.FONTES_DESENHO)),
          Propriedade("negrito", "Negrito", "Letra", ESCOLHA, opcoes=_SIM_NAO),
          Propriedade("italico", "Itálico", "Letra", ESCOLHA, opcoes=_SIM_NAO))
_MARGEM = Propriedade("margem", "Margem do texto à borda (mm no papel)", "Caixa", NUMERO, grandeza="adimensional",
                      minimo=0.0, casas=1)
_BORDA = Propriedade("borda", "Estilo da borda", "Caixa", ESCOLHA, opcoes=_opcoes(el.ESTILOS_BORDA))
_ESPESSURA_BORDA = Propriedade("espessura_borda", "Espessura da linha (mm no papel)", "Caixa", NUMERO,
                               grandeza="adimensional", minimo=0.0, minimo_inclusivo=False, casas=2)
_TERMINACAO = Propriedade("terminacao", "Ponta da chamada", "Chamada", ESCOLHA,
                          opcoes=_opcoes(el.TERMINACOES_CHAMADA))
DESCRICOES_DESENHO = {
    "Texto": DescricaoObjeto("Texto", "texto", (_NOME, _TEXTO, _ALTURA, _ANGULO)),
    "Nível": DescricaoObjeto("Nível", "nivel", (
        _NOME, Propriedade("texto", "Texto (vazio = cota da planta)", "Nível", TEXTO, obrigatorio=False),
        Propriedade("estilo", "Estilo", "Nível", ESCOLHA, opcoes=(("Em planta", "planta"), ("Em vista", "vista"))))),
    "Inclinação": DescricaoObjeto("Inclinação", "inclinacao", (
        _NOME, Propriedade("texto", "Texto de cima", "Inclinação", TEXTO, obrigatorio=False),
        Propriedade("inclinacao", "Inclinação (%)", "Inclinação", NUMERO, grandeza="adimensional", casas=2),
        _ALTURA)),
    "Nota": DescricaoObjeto("Nota", "nota", (
        _NOME, _TEXTO, _ALTURA, *_LETRA,
        Propriedade("largura", "Largura (mm no papel)", "Caixa", NUMERO, grandeza="adimensional", minimo=0.0,
                    minimo_inclusivo=False, casas=0),
        _MARGEM, _BORDA, _ESPESSURA_BORDA,
        Propriedade("cor_fundo", "Cor do fundo", "Caixa", ESCOLHA, opcoes=CORES_NOTA),
        Propriedade("opacidade", "Opacidade (0 a 1)", "Caixa", NUMERO, grandeza="adimensional", minimo=0.0,
                    maximo=1.0, casas=2),
        _ANGULO)),
    # pedidos de 10/11/2026 04h59 a 05h01
    "Título": DescricaoObjeto("Título da planta", "titulo_planta", (
        _NOME, Propriedade("texto", "Título", "Texto", TEXTO), _ALTURA, *_LETRA)),
    "Nuvem": DescricaoObjeto("Nuvem de revisão", "nuvem", (
        _NOME, Propriedade("texto", "Revisão (no meio)", "Texto", TEXTO, obrigatorio=False), _ALTURA,
        _ESPESSURA_BORDA)),
    "Chamada": DescricaoObjeto("Texto com chamada", "chamada", (
        _NOME, _TEXTO, _ALTURA, *_LETRA, _TERMINACAO)),
    "Tag": DescricaoObjeto("Tag", "tag", (
        _NOME, _TEXTO, _ALTURA, *_LETRA, _TERMINACAO,
        Propriedade("forma_tag", "Forma", "Caixa", ESCOLHA, opcoes=_opcoes(el.FORMAS_TAG)),
        _MARGEM, _BORDA, _ESPESSURA_BORDA)),
}
# 22/11/2026 21h01 e 21h03 (Eng. Rodrigo): hachura «totalmente personalizável» (padrão, cor, transparência, escala,
# ângulo, vértices) e com fundo sólido de cor e transparência próprias. Cores em #RRGGBB (o botão abre a paleta);
# vértices «x;y | x;y | ...» em m (acrescentar ou apagar um par muda o polígono)
ACAO_COR_HACHURA, ACAO_FUNDO_HACHURA = "cor_hachura", "fundo_hachura"
DESCRICOES_DESENHO["Hachura"] = DescricaoObjeto("Hachura", "hachura", (
    _NOME,
    Propriedade("padrao_hachura", "Padrão", "Padrão", ESCOLHA, opcoes=tuple(
        (_ph.rotulo(n), n) for n in _ph.ORDEM if n in el.PADROES_HACHURA)),
    Propriedade("escala_hachura", "Escala do padrão", "Padrão", NUMERO, grandeza="adimensional", minimo=0.0,
                minimo_inclusivo=False, casas=2),
    Propriedade("angulo_hachura", "Ângulo do padrão", "Padrão", NUMERO, grandeza="angulo", casas=1),
    Propriedade("cor", "Cor das linhas (vazio = da layer)", "Linhas", TEXTO, obrigatorio=False,
                botoes=((ACAO_COR_HACHURA, "cor", "Escolher a cor"),)),
    Propriedade("transparencia", "Transparência das linhas (%)", "Linhas", NUMERO, grandeza="adimensional",
                minimo=0.0, maximo=100.0, casas=0),
    Propriedade("fundo_hachura", "Cor do fundo sólido (vazio = sem fundo)", "Fundo", TEXTO, obrigatorio=False,
                botoes=((ACAO_FUNDO_HACHURA, "cor", "Escolher a cor do fundo"),)),
    Propriedade("transparencia_fundo", "Transparência do fundo (%)", "Fundo", NUMERO, grandeza="adimensional",
                minimo=0.0, maximo=100.0, casas=0),
    Propriedade("borda_hachura", "Estilo da borda", "Borda", ESCOLHA, opcoes=_opcoes(el.ESTILOS_BORDA)),
    Propriedade("espessura_borda_hachura", "Espessura da borda (mm no papel; 0 = fina)", "Borda", NUMERO,
                grandeza="adimensional", minimo=0.0, maximo=2.0, casas=2),
    Propriedade("cor_borda", "Cor da borda (vazio = a das linhas)", "Borda", TEXTO, obrigatorio=False,
                botoes=(("cor_borda_hachura", "cor", "Escolher a cor da borda"),)),
    Propriedade("vertices", "Vértices (x;y em m, separados por |)", "Contorno", TEXTO),
))
ACAO_COR_BORDA_HACHURA = "cor_borda_hachura"


def descricao_hachura(nomes=()) -> DescricaoObjeto:
    """A hachura no painel com a escolha de uma das hachuras do usuário (21h05), que copia a aparência dela."""
    base = DESCRICOES_DESENHO["Hachura"]
    escolha = Propriedade("predefinida", "Aplicar uma das minhas hachuras", "Padrão", ESCOLHA,
                          opcoes=(("—", ""), *((n, n) for n in nomes)), obrigatorio=False)
    return DescricaoObjeto(base.tipo, base.icone, (base.propriedades[0], escolha, *base.propriedades[1:]))


def _cor_valida(valor) -> bool:
    import re
    return isinstance(valor, str) and (valor == "" or re.fullmatch(r"#[0-9A-Fa-f]{6}", valor.strip()) is not None)


def _texto_dos_vertices(pontos) -> str:
    return SEPARADOR_LINHAS.join(f"{x:.3f};{y:.3f}".replace(".", ",") for x, y in pontos)


def _vertices_do_texto(texto: str):
    """«x;y | x;y | ...» → pontos; None se algum par não se lê ou se o polígono não é simples."""
    from estructo.geometria import poligonos as pg
    from estructo.unidades import ler_numero
    pontos = []
    try:
        for par in str(texto).split("|"):
            if not par.strip():
                continue
            x, y = par.split(";")
            pontos.append((ler_numero(x), ler_numero(y)))
    except (TypeError, ValueError):
        return None
    if pg.problemas_poligono(pontos) or abs(pg.area_assinada(pontos)) <= pg.TOL:
        return None
    return pontos


# cotas (11/11/2026): o texto vazio é a medida; "<>" no texto é trocado por ela. Tamanho, fonte e símbolo vêm do
# estilo de cota do projeto (Desenho › Cotas › Estilo de cota)
_TEXTO_COTA = Propriedade("texto", "Texto (vazio = medida; <> = medida)", "Cota", TEXTO, obrigatorio=False)
DESCRICOES_DESENHO.update({
    "Cota linear": DescricaoObjeto("Cota linear", "cota_linear", (
        _NOME, _TEXTO_COTA,
        Propriedade("orientacao", "Direção", "Cota", ESCOLHA,
                    opcoes=(("Pela posição", ""), ("Horizontal", "horizontal"), ("Vertical", "vertical"))))),
    **{t: DescricaoObjeto(t, ic, (_NOME, _TEXTO_COTA)) for t, ic in (
        ("Cota alinhada", "cota_alinhada"), ("Cota angular", "cota_angular"), ("Cota de arco", "cota_arco"),
        ("Cota de raio", "cota_raio"), ("Cota de diâmetro", "cota_diametro"))},
})


DESCRICAO_EIXO = DescricaoObjeto("Eixo", "eixos", (Propriedade("nome", "Nome", "Identificação", TEXTO),))


class AtributosEixo:
    """J.3i: eixo de locação no painel (nome único no edifício)."""
    tipo_titulo = "Eixo"

    def __init__(self, eixo: el.Eixo, edificio: Edificio | None = None) -> None:
        self.eixo, self.edificio = eixo, edificio

    def titulos_em_uso(self) -> list[str]:
        return [x.nome for x in self.edificio.eixos] if self.edificio else [self.eixo.nome]

    def get(self, chave: str, padrao: Any = None) -> Any:
        return getattr(self.eixo, chave, padrao)

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    def __setitem__(self, chave: str, valor: Any) -> None:
        setattr(self.eixo, chave, valor)


class AtributosDesenho:
    tipo_titulo = "Desenho"

    def __init__(self, desenho: el.DesenhoPlanta, pavimento: Pavimento | None = None, hachuras=()) -> None:
        self.desenho, self.pavimento = desenho, pavimento
        self.hachuras = tuple(hachuras)                  # hachuras do usuário (biblioteca_hachuras.Predefinida)

    def titulos_em_uso(self) -> list[str]:
        return [x.nome for x in self.pavimento.desenhos] if self.pavimento else [self.desenho.nome]

    def get(self, chave: str, padrao: Any = None) -> Any:
        d = self.desenho
        if chave == "texto":
            return d.texto.replace("\n", SEPARADOR_LINHAS)
        if chave == "transparencia":                     # hachura (22/11/2026): em % no painel, opacidade no modelo
            return round((1.0 - d.opacidade) * 100.0, 4)
        if chave == "transparencia_fundo":
            return round((1.0 - d.opacidade_fundo) * 100.0, 4)
        if chave == "angulo_hachura":                    # graus no modelo; a grandeza "angulo" do painel é rad
            return math.radians(d.angulo_hachura)
        if chave == "vertices":
            return _texto_dos_vertices(d.pontos)
        if chave == "predefinida":
            return ""
        return getattr(d, chave, padrao)

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    def __setitem__(self, chave: str, valor: Any) -> None:
        d = self.desenho
        if chave == "texto" and isinstance(valor, str):
            valor = valor.replace(SEPARADOR_LINHAS, "\n")
        elif chave == "transparencia":
            chave, valor = "opacidade", round(1.0 - min(max(float(valor), 0.0), 100.0) / 100.0, 6)
        elif chave == "transparencia_fundo":
            chave, valor = "opacidade_fundo", round(1.0 - min(max(float(valor), 0.0), 100.0) / 100.0, 6)
        elif chave == "angulo_hachura":
            valor = round(math.degrees(float(valor)), 6)
        elif chave == "predefinida":
            from estructo.desenho import biblioteca_hachuras as bh
            p = next((x for x in self.hachuras if x.nome == valor), None)
            if p is not None:
                bh.aplicar(d, p)
            return
        elif chave in ("cor", "fundo_hachura", "cor_borda") and d.tipo == "Hachura":
            if not _cor_valida(valor):
                return                                   # cor que não se lê: fica a anterior
            valor = valor.strip().upper()
        elif chave == "vertices":
            pontos = valor if isinstance(valor, list) else _vertices_do_texto(valor)
            if pontos is None:
                return                                   # polígono inválido: fica o anterior
            chave, valor = "pontos", [tuple(q) for q in pontos]
        setattr(d, chave, valor)


class AtributosLaje(_NaOcorrencia):
    """A laje como dicionário para o inspector; os títulos numeram por planta."""
    tipo_titulo = "Laje"
    criterios: tuple = ()                   # do projeto, para a verificação da laje π

    def __init__(self, laje: el.Laje, pavimento: Pavimento | None = None, edificio=None) -> None:
        self.laje, self.pavimento, self.edificio = laje, pavimento, edificio

    def _elemento(self):
        return self.laje

    def titulos_em_uso(self) -> list[str]:
        return [x.nome for x in self.pavimento.lajes] if self.pavimento else [self.laje.nome]

    def _verificacao_do_pi(self) -> str:
        """PRE.23: o painel mais desfavorável, com a armadura calculada na hora."""
        from estructo.lajes import paineis_pi as lpi
        if self.edificio is None or self.pavimento is None:
            return "—"
        paineis = []
        for i in self.edificio.instancias_de(self.pavimento.id):
            if not self.na_ocorrencia() or i.indice == self.ocorrencia:
                v = lpi.verificar(self.edificio, self.pavimento.id, i.indice, self.criterios).get(self.laje.id)
                paineis += v.paineis if v is not None else []
        p = lpi.VerificacaoPi(paineis).pior
        if p is None or p.motivo:
            return f"NÃO VERIFICADA: {p.motivo if p else 'sem painéis'}"
        return f"Atende, {100 * p.aproveitamento:.0f} % em {p.peca.nome}" if p.ok else f"NÃO ATENDE: {p.peca.nome}, {p.peca.texto_da_falta}"

    def _verificacao_alveolar(self) -> str:
        """PRE.8b: o resultado do painel mais desfavorável da laje, na ocorrência escolhida ou em todas."""
        from estructo.lajes import paineis_alveolares as lpa
        from estructo.modelo import pavimento_tipo as pt
        from estructo.modelo.pecas_alveolares import texto_da_falta, texto_do_apoio
        if self.edificio is None or self.pavimento is None:
            return "—"
        paineis = []
        for i in self.edificio.instancias_de(self.pavimento.id):
            if self.na_ocorrencia() and i.indice != self.ocorrencia:
                continue
            v = lpa.verificar(self.edificio, self.pavimento.id, pt.ler(self.laje, self.pavimento.id, i.indice), i.indice)
            if v.motivo:
                return f"NÃO VERIFICADA: {v.motivo}"
            paineis += v.paineis
        p = lpa.VerificacaoLaje(paineis=paineis).pior
        if p is None or p.motivo:
            return f"NÃO VERIFICADA: {p.motivo if p else 'sem painéis'}"
        if not p.ok:
            return f"NÃO ATENDE: {texto_da_falta(p)}"
        curto = next((x for x in paineis if x.apoio_curto), None)
        return f"Atende, {100 * p.aproveitamento:.0f} % da tabela" + (f"; {texto_do_apoio(curto)}" if curto else "")

    def get(self, chave: str, padrao: Any = None) -> Any:
        n = self.laje.nervura
        if chave.startswith("nervura_"):                 # P.11a
            if n is None:
                return padrao
            if n.painel is not None and chave == "nervura_forma":           # PRE.8
                return f"{n.painel.nome} {n.painel.fabricante}".strip()
            if chave == "nervura_altura":
                return f"{self.laje.espessura * 100:g} cm".replace(".", ",")
            if chave in ("nervura_apoio", "nervura_ate"):
                from estructo.modelo.alveolares import criterios_guardados
                return getattr(criterios_guardados(n), chave[8:])
            if chave == "nervura_ajustes":
                return f"{len(n.ajustes)} {'ajustes' if len(n.ajustes) > 1 else 'ajuste'} à mão" if n.ajustes else "Automáticos"
            if chave == "nervura_armacao":
                return n.armacao
            if chave == "nervura_tabela":
                from estructo.modelo.tabelas_alveolares import nome_da_tabela
                return nome_da_tabela(n.tabela) if n.tabela is not None else "Nenhuma"
            if chave == "nervura_verificacao":
                return self._verificacao_do_pi() if self.laje.tipo == el.LAJE_PI else self._verificacao_alveolar()
            if chave == "nervura_paineis":
                return str(len(n.paineis))
            if chave == "nervura_forma":
                return n.forma.nome or "—"
            if chave == "nervura_capa":
                return n.capa
            if chave == "nervura_angulo":
                return math.radians(n.angulo)            # grandeza "angulo" é rad no interno da tela
            if chave == "nervura_vazios":
                return str(len(n.vazios))
        if chave in CAMPOS_BASE_ELASTICA_HORIZONTAL:     # BE.2: kx, ky do BEL
            h = list(getattr(self.laje, "base_elastica_horizontal", None) or ()) + [0.0, 0.0]
            return float(h[CAMPOS_BASE_ELASTICA_HORIZONTAL[chave]])
        lido = self._ler_na_ocorrencia(chave)
        return getattr(self.laje, chave, padrao) if lido is _NADA else lido

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    def __setitem__(self, chave: str, valor: Any) -> None:
        if chave in CAMPOS_BASE_ELASTICA_HORIZONTAL:     # BE.2: lista nova (o desfazer guarda o valor, não a lista)
            h = (list(getattr(self.laje, "base_elastica_horizontal", None) or ()) + [0.0, 0.0])[:2]
            h[CAMPOS_BASE_ELASTICA_HORIZONTAL[chave]] = float(valor or 0.0)
            self.laje.base_elastica_horizontal = h
            return
        setattr(self.laje, chave, valor)


class AtributosAbertura:
    tipo_titulo = "Abertura"

    def __init__(self, abertura: el.Abertura, pavimento: Pavimento | None = None) -> None:
        self.abertura, self.pavimento = abertura, pavimento

    def titulos_em_uso(self) -> list[str]:
        return [x.nome for x in self.pavimento.aberturas] if self.pavimento else [self.abertura.nome]

    def get(self, chave: str, padrao: Any = None) -> Any:
        if chave == "laje":
            laje = next((x for x in self.pavimento.lajes if x.id == self.abertura.laje_id), None) \
                if self.pavimento else None
            return laje.nome if laje is not None else "—"
        return getattr(self.abertura, chave, padrao)

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    def __setitem__(self, chave: str, valor: Any) -> None:
        setattr(self.abertura, chave, valor)


class AtributosFuroViga:
    tipo_titulo = "FuroViga"

    def __init__(self, furo: el.FuroViga, pavimento: Pavimento | None = None) -> None:
        self.furo, self.pavimento = furo, pavimento

    def titulos_em_uso(self) -> list[str]:
        return [x.nome for x in self.pavimento.furos_viga] if self.pavimento else [self.furo.nome]

    def get(self, chave: str, padrao: Any = None) -> Any:
        if chave == "viga":
            viga = next((v for v in self.pavimento.vigas if v.id == self.furo.viga_id), None) \
                if self.pavimento else None
            return viga.nome if viga is not None else "—"
        if chave == "titulo":
            return self.furo.titulo()
        return getattr(self.furo, chave, padrao)

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    def __setitem__(self, chave: str, valor: Any) -> None:
        setattr(self.furo, chave, valor)


class AtributosConsolo:
    tipo_titulo = "Consolo"

    def __init__(self, consolo, pavimento: Pavimento | None = None, edificio=None) -> None:
        self.consolo, self.pavimento, self.edificio = consolo, pavimento, edificio

    @property
    def no_pilar(self) -> bool:
        return self.edificio is not None and any(q.id == self.consolo.hospedeiro_id for q in self.edificio.pilares)

    def titulos_em_uso(self) -> list[str]:
        return [x.nome for x in self.pavimento.consolos] if self.pavimento else [self.consolo.nome]

    def get(self, chave: str, padrao: Any = None) -> Any:
        if chave == "dono":
            donos = (*(self.edificio.pilares if self.edificio else ()), *(self.pavimento.vigas if self.pavimento else ()))
            return next((x.nome for x in donos if x.id == self.consolo.hospedeiro_id), "—")
        return getattr(self.consolo, chave, padrao)

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    def __setitem__(self, chave: str, valor: Any) -> None:
        setattr(self.consolo, chave, valor)


MOLA = "mola"                    # MET.43: a ponta com a mola da ligação calculada


def _mola_da_ligacao(objetos, ponta: str) -> tuple:
    """A opção da ponta semirrígida, que só a ligação calculada põe: aparece quando alguma das barras a tem."""
    return _opcao_da_mola({b.semirrigidas[ponta]["sj"] for o in objetos if (b := getattr(o, "obj", None)) is not None and bm.mola_na_ponta(b, ponta)}, "Semirrígido")


def _placa_com_mola(o) -> dict | None:
    """MET.43c: a mola da placa de base no pilar metálico do adaptador `o`."""
    p = getattr(o, "pilar", None)
    return p.semirrigidas.get(el.BASE_DO_PILAR) if p is not None and not p.base_articulada_portico and p.lances and p.lances[0].perfil else None


def _mola_da_placa(objetos) -> tuple:
    return _opcao_da_mola({m["sj"] for o in objetos if (m := _placa_com_mola(o))}, "Semirrígida")


def _opcao_da_mola(molas: set[float], nome: str) -> tuple:
    if not molas:
        return ()
    k = f" ({formatar_grandeza(molas.pop(), 'momento', 0, com_unidade=True)}/rad)" if len(molas) == 1 else " da ligação"
    return ((f"{nome}{k}", MOLA),)


def descricao_barra_metalica(edificio, objetos) -> DescricaoObjeto:
    """MET.20c: a barra de aço fora do pavimento (contraventamento, terça, banzo, viga inclinada)."""
    from estructo.modelo.barras_metalicas import COM_CONTRAFLECHA, FUNCOES, LADOS_DA_CURVA, NA_ALTURA, NO_PLANO
    pontas = [Propriedade(f"{ponta}_{k}", f"{texto}: {nome}", "Pontas", NUMERO, grandeza="comprimento", casas=3)
              for ponta, texto in (("inicio", "Início"), ("fim", "Fim")) for k, nome in enumerate(("X", "Y", "cota"))]
    return DescricaoObjeto("Barra metálica", "barra_metalica", (
        Propriedade("nome", "Nome", "Identificação", TEXTO),
        Propriedade("funcao", "Função", "Identificação", ESCOLHA, opcoes=_opcoes(FUNCOES)),
        *(p if p.chave != "perfil_familia" else dataclasses.replace(p, opcoes=p.opcoes[1:])      # sem «Concreto (b × h)»
          for p in _propriedades_do_perfil(edificio, objetos, em_barra=True)),
        *((Propriedade("vaos_extremos", "Vãos extremos", "Seção", CALCULADO, calcular=lambda o: o.get("vaos_extremos"),     # MET.9k
                       ajuda="O primeiro e o último perfil da terça com transpasse, em chapa mais grossa. Muda na macro de terças"),)
          if any(getattr(o.obj, "chapa_extremo", 0.0) for o in objetos) else ()),
        *([_contraflecha()] if any(o.get("funcao") in COM_CONTRAFLECHA for o in objetos) else []),
        Propriedade("angulo", "Giro da seção", "Seção", NUMERO, grandeza="angulo", casas=1),
        Propriedade("pos_plano", "No plano", "Posição em relação à linha", ESCOLHA, opcoes=_opcoes(NO_PLANO),            # MET.32
                    ajuda="De que lado da linha fica o perfil, para quem olha do início para o fim. Na barra de prumo, em planta"),
        Propriedade("pos_altura", "Na altura", "Posição em relação à linha", ESCOLHA, opcoes=_opcoes(NA_ALTURA)),
        *(Propriedade(c, rotulo, "Posição em relação à linha", NUMERO, grandeza="comprimento", casas=3, ajuda=ajuda) for c, rotulo, ajuda in (
            ("desloc_lateral", "Deslocar para a direita", "Negativo, para a esquerda"),
            ("desloc_altura", "Deslocar para cima", "Negativo, para baixo"),
            ("ponta_inicio", "Passar do início", "Quanto o perfil passa da ponta da linha. Negativo, para antes dela"),
            ("ponta_fim", "Passar do fim", "Quanto o perfil passa da ponta da linha. Negativo, para antes dela"))),
        Propriedade("flecha", "Flecha", "Curva", NUMERO, grandeza="comprimento", casas=3,            # AS.4c
                    ajuda="Quanto o meio da barra sai da reta entre as pontas. Zero, barra reta"),
        Propriedade("curva_para", "Para", "Curva", ESCOLHA, opcoes=_opcoes(LADOS_DA_CURVA),
                    ajuda="Para que lado o meio da barra sai, para quem olha do início para o fim. Na barra de prumo, em planta"),
        Propriedade("raio", "Raio", "Curva", CALCULADO, calcular=lambda o: o.get("raio"), ajuda="Do arco da linha lançada"),
        *pontas,
        Propriedade("macro", "Macro", "Identificação", CALCULADO, calcular=lambda o: o.get("macro"),        # MET.20d
                    em_bloco=_macros_das_barras, ajuda="A macro que criou a barra. Os parâmetros dela mudam na vista de trabalho, com um clique na barra"),
        Propriedade("conjunto", "Conjunto", "Identificação", CALCULADO, calcular=lambda o: o.get("conjunto"),        # MET.25
                    em_bloco=_conjuntos_das_pecas, ajuda="As peças soldadas na fábrica com esta. «Peça individual» sai sozinha"),
        Propriedade("comprimento", "Comprimento", "Pontas", CALCULADO, calcular=lambda o: o.get("comprimento")),
        Propriedade("massa", "Massa", "Pontas", CALCULADO, calcular=lambda o: o.get("massa")),
        *(Propriedade(f"carga_{c}", rotulo, "Carga por metro da barra", NUMERO, grandeza="forca_por_comprimento", casas=3)
          for c, rotulo in (("permanente", "Permanente"), ("variavel", "Variável"))),
        Propriedade("sem_peso_proprio", "Desabilitar peso próprio", "Carga por metro da barra", ESCOLHA, opcoes=SIM_NAO,       # D-3592
                    ajuda="O peso do perfil entra sozinho no caso Peso próprio. «Sim» tira o desta barra"),
        Propriedade("cargas_3d", "Outras cargas", "Carga por metro da barra", CALCULADO, calcular=lambda o: o.get("cargas_3d"),       # MET.35
                    ajuda="As lançadas com Carga em barra, em Modelo › Cargas na estrutura. Editar carga abre a lista delas"),
        *(Propriedade(f"articulada_{k}", rotulo, "Extremos", ESCOLHA, opcoes=(("Engastado", False), ("Articulado", True), *_mola_da_ligacao(objetos, k)))
          for k, rotulo in (("inicio", "Início"), ("fim", "Fim"))),
        Propriedade("so_tracao", "Trabalha", "Extremos", ESCOLHA, opcoes=(("À tração e à compressão", False), ("Só à tração (flexível)", True)),
                    ajuda="A barra afrouxa quando seria comprimida, como o tirante. A barra redonda e o cabo de aço são sempre assim"),
        *_propriedades_da_flambagem(pilar=bool(objetos) and all(o.get("funcao") in fl.EM_PE for o in objetos))))


class AtributosBarraMetalica(_ComFlambagem):
    """Adaptador do painel; aplica pelo comando de domínio, uma ação só no Ctrl+Z."""
    tipo_titulo = "Barra metálica"
    dominio = True

    def __init__(self, barra, edificio) -> None:
        self.obj, self.edificio = barra, edificio

    def _digitados(self) -> dict:
        return self.obj.flambagem

    def titulos_em_uso(self) -> list[str]:
        return [b.nome for b in self.edificio.barras_metalicas]

    def get(self, chave: str, padrao: Any = None) -> Any:
        ponta, _, k = chave.partition("_")
        if ponta in ("inicio", "fim") and k.isdigit():
            return float(getattr(self.obj, ponta)[int(k)])
        if chave in CAMPOS_FLAMBAGEM:
            return self._ler_flambagem(chave)
        if ponta == "articulada" and bm.mola_na_ponta(self.obj, k):
            return MOLA
        if chave == "perfil_familia":
            return _familia_do_perfil(self)
        if ponta == "medida":
            from estructo.modelo.perfis_metalicos import medidas_do_variavel
            return (medidas_do_variavel(self.obj.perfil) or (padrao,) * 5)[int(k)]
        if chave == "comprimento":
            from estructo.modelo.barras_metalicas import comprimento_montado
            return f"{formatar_numero(comprimento_montado(self.obj), 3)} m"
        if chave == "cargas_3d":
            from estructo.aplicacoes.cargas_em_3d import rotulo
            return "; ".join(map(rotulo, self.obj.cargas_3d)) or "—"
        if chave == "raio":
            from estructo.modelo.barras_metalicas import arco as arco_da_barra
            arco = arco_da_barra(self.obj)
            return "—" if arco is None else f"{formatar_numero(arco.raio, 3)} m"
        if chave == "massa":
            from estructo.modelo.barras_metalicas import massa
            return f"{formatar_numero(massa(self.obj), 1)} kg"
        if chave == "vaos_extremos":
            from estructo.modelo.barras_metalicas import pecas_da_linha
            return pecas_da_linha(self.obj)[0][2]
        if chave == "conjunto":
            return _conjunto_da_peca(self.edificio, self.obj.id)
        if chave == "macro":
            from estructo.modelo.conjuntos_metalicos import da_barra
            return _texto_da_macro(da_barra(self.edificio, self.obj.id))
        return getattr(self.obj, chave, padrao)

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    @staticmethod
    def comando(edificio, objetos, alteracoes: dict):
        from estructo.modelo import comandos as cm
        from estructo.modelo.barras_metalicas import CURVA, POSICAO, do_tirante, erro_da_curva
        alterados = []
        for o in objetos:
            campos = {c: v for c, v in alteracoes.items() if c in (*POSICAO, *CURVA, "nome", "funcao", "angulo", "articulada_inicio", "articulada_fim", "so_tracao",
                                                                   "perfil", "contraflecha", "carga_permanente", "carga_variavel", "sem_peso_proprio")}
            for k in bm.PONTAS:                                                    # MET.43
                if (c := f"articulada_{k}") in campos and campos[c] == MOLA:
                    del campos[c]
                elif c in campos and k in o.obj.semirrigidas:
                    campos["semirrigidas"] = {q: m for q, m in campos.get("semirrigidas", o.obj.semirrigidas).items() if q != k}
            if "perfil" not in campos and "perfil_familia" in alteracoes:
                campos["perfil"] = _perfil_da_familia(o, alteracoes["perfil_familia"])
            if any(c.startswith("medida_") for c in alteracoes):
                campos["perfil"] = _com_medidas(campos.get("perfil", o.obj.perfil), alteracoes)
            if CAMPOS_FLAMBAGEM & set(alteracoes):
                campos["flambagem"] = _com_flambagem(o.obj.flambagem, alteracoes)
            campos |= do_tirante(campos.get("perfil", ""))                         # MET.39
            for ponta in ("inicio", "fim"):
                p = tuple(alteracoes.get(f"{ponta}_{k}", getattr(o.obj, ponta)[k]) for k in range(3))
                if p != tuple(getattr(o.obj, ponta)):
                    campos[ponta] = p
            if campos.get("flecha", o.obj.flecha) and (erro := erro_da_curva(dataclasses.replace(o.obj, **campos))):         # AS.4c
                raise cm.ComandoRecusado(f"{o.obj.nome}: {erro.rstrip('.')}")
            if campos:
                alterados += cm.alterar(edificio, o.obj.id, **campos).alterados
        nome = objetos[0].obj.nome if len(objetos) == 1 else f"{len(objetos)} barras"
        if alterados and any(c in alteracoes for c in CURVA):                    # AS.4f: o que as macros apoiam nela segue a curva
            from estructo.modelo.conjuntos_metalicos import com_as_barras
            return com_as_barras(edificio, [x.depois for x in alterados], f"Alterar {nome}")
        return cm.Diferenca(f"Alterar {nome}", edificio.id, alterados=tuple(alterados)) if alterados else None


class _DetalheMetalico:
    """MET.25: adaptador da chapa e do grupo de parafusos; aplica pelo comando de domínio, uma ação só no Ctrl+Z."""
    dominio = True
    campo, plural = "", ""

    def __init__(self, objeto, edificio) -> None:
        self.obj, self.edificio = objeto, edificio

    def titulos_em_uso(self) -> list[str]:
        return [x.nome for x in getattr(self.edificio, self.campo)]

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    @classmethod
    def comando(cls, edificio, objetos, alteracoes: dict):
        from estructo.modelo import comandos as cm
        alterados = []
        for o in objetos:
            if campos := o.campos_de(alteracoes):
                alterados += cm.alterar(edificio, o.obj.id, **campos).alterados
        nome = objetos[0].obj.nome if len(objetos) == 1 else f"{len(objetos)} {cls.plural}"
        return cm.Diferenca(f"Alterar {nome}", edificio.id, alterados=tuple(alterados)) if alterados else None


def _conjunto_da_peca(edificio, ident: str) -> str:
    """«Soldada em P1, com 3 peças» ou «Peça individual»."""
    return _textos_dos_conjuntos(edificio, [ident])[0]


def _conjuntos_das_pecas(objetos) -> list[str]:
    return _textos_dos_conjuntos(objetos[0].edificio, [o.obj.id for o in objetos])


def _textos_dos_conjuntos(edificio, ids) -> list[str]:
    from estructo.modelo import pecas_soldadas as ps
    da_peca = {i: c for c in ps.conjuntos(edificio) for i in c.ids}
    todas = ps.pecas(edificio) if da_peca else {}
    return ["Peça individual" if (c := da_peca.get(i)) is None else f"{len(c.ids)} peças, principal {todas[c.principal][1].nome}" for i in ids]


def _furos_das_chapas(objetos) -> list[str]:
    from estructo.geometria.pecas_de_aco import com_os_oblongos, furos_da_chapa, lendo
    edificio = objetos[0].edificio
    with lendo(edificio):
        return [str(len(furos_da_chapa(edificio, o.obj)) + len(com_os_oblongos(edificio, o.obj).oblongos) or "—") for o in objetos]


def _classes_das_chapas(objetos) -> list[str]:
    from estructo.modelo import pecas_soldadas as ps
    edificio = objetos[0].edificio
    todas = ps.pecas(edificio)
    return [ps.classe(edificio, o.obj.id, todas) for o in objetos]


def _dos_parafusos(objetos, chave: str) -> list[str]:
    from estructo.geometria import pecas_de_aco as pa
    from estructo.modelo import pecas_soldadas as ps
    edificio = objetos[0].edificio
    todas = ps.pecas(edificio) if chave == "presas" else {}
    with pa.lendo(edificio):
        pegas = [[g for g in pa.pegas(edificio, o.obj) if g.trechos] for o in objetos]
    if chave == "comprimentos":
        return [", ".join(dict.fromkeys(pa.comprimento(o.obj, g.espessura) for g in gs)) or "—" for o, gs in zip(objetos, pegas)]
    fora = [len(o.obj.lugares) - len(gs) for o, gs in zip(objetos, pegas)]
    return [(", ".join(dict.fromkeys(todas[i][1].nome for g in gs for i in g.ids if i in todas)) or "nenhuma peça") + (f"; {n} fora das peças" if gs and n else "")
            for gs, n in zip(pegas, fora)]


def _macros_das_barras(objetos) -> list[str]:
    da_barra = {i: c for c in reversed(objetos[0].edificio.conjuntos_metalicos) for i in c.barras.values()}
    return [_texto_da_macro(da_barra.get(o.obj.id)) for o in objetos]


def _texto_da_macro(macro) -> str:
    return f"{macro.nome} ({macro.tipo.lower()})" if macro is not None else "—"


def descricao_chapa_metalica(objetos) -> DescricaoObjeto:
    from estructo.aco.fabricacao import CHAPAS_COMERCIAIS
    from estructo.aco.materiais import acos
    from estructo.modelo.pecas_soldadas import PEDACO_MAXIMO, POSICOES
    aco = Propriedade("aco", "Aço", "Chapa", ESCOLHA, opcoes=_opcoes(dict.fromkeys((*(a.nome for a in acos()), *(o.obj.aco for o in objetos)))))
    fabricacao = (Propriedade("classe", "Classe", "Fabricação", CALCULADO, calcular=lambda o: o.get("classe"), em_bloco=_classes_das_chapas),
                  Propriedade("conjunto", "Conjunto", "Fabricação", CALCULADO, calcular=lambda o: o.get("conjunto"), em_bloco=_conjuntos_das_pecas))
    if all(o.obj.perfil for o in objetos):                   # MET.28d
        return DescricaoObjeto("Cantoneira de ligação", "chapa_metalica", (
            Propriedade("nome", "Nome", "Identificação", TEXTO),
            Propriedade("perfil", "Perfil", "Cantoneira", CALCULADO, calcular=lambda o: o.obj.perfil),
            Propriedade("espessura", "Comprimento", "Cantoneira", NUMERO, grandeza="comprimento_armadura", minimo=10.0, maximo=PEDACO_MAXIMO, casas=1),
            dataclasses.replace(aco, grupo="Cantoneira"),
            Propriedade("massa", "Massa", "Cantoneira", CALCULADO, calcular=lambda o: o.get("massa"), ajuda="Sem descontar os furos"), *fabricacao))
    aviso = "" if all(o.retangular for o in objetos) else "Chapa dobrada: as medidas da chapa aberta" if all(o.obj.dobras for o in objetos) else \
        "Chapa por contorno: as medidas da caixa"
    trabalho = [Propriedade(c, r, "Chapa", CALCULADO, calcular=lambda o, c=c: o.get(c), ajuda=a) for c, r, a in (          # AS.7
        ("dobras", "Dobras", "Ângulo e raio interno; a barra «Chapas» da vista de trabalho dobra e tira as dobras"),
        ("bordas", "Chanfro de solda", "Lados chanfrados, ângulo e nariz"), ("oblongos", "Furos oblongos", "Largura × comprimento"),
        ("escareados", "Furos escareados", "Diâmetro da boca × ângulo do cone; a barra «Chapas» da vista de trabalho abre e tira"))
        if any(getattr(o.obj, c) for o in objetos)]
    lados = [Propriedade(c, r, "Chapa", CALCULADO, calcular=lambda o, c=c: o.texto_do_lado(c), ajuda=aviso) if aviso else
             Propriedade(c, r, "Chapa", NUMERO, grandeza="comprimento_armadura", minimo=10.0, casas=1)
             for c, r in (("largura", "Largura"), ("altura", "Altura"))]
    if any(o.obj.aba for o in objetos):                  # AS.9u4: a chapa dobrada em L
        lados.append(Propriedade("dobrada", "Segunda aba", "Chapa", CALCULADO, calcular=lambda o: o.get("dobrada"), ajuda="A largura é a da primeira aba. As duas se medem por fora"))
    if any(o.obj.calandrada for o in objetos):               # AS.6e: a tira curvada, com as medidas dela aberta
        from estructo.unidades import formatar_numero
        medida = lambda rotulo, valor, casas=1: Propriedade(rotulo.lower().replace(" ", "_"), rotulo, "Chapa", CALCULADO,
                                                   calcular=lambda o: f"{formatar_numero(valor(o.obj), casas)} mm" if o.obj.calandrada else "")
        primeira = (medida("Espessura", lambda c: c.calandrada, 2), medida("Comprimento aberta", lambda c: 1000 * c.desenvolvida),
                    medida("Largura", lambda c: c.espessura), medida("Raio externo", lambda c: 1000 * c.arco[0]))
        lados = []
    else:
        primeira = None
    return DescricaoObjeto("Chapa metálica", "chapa_metalica", (
        Propriedade("nome", "Nome", "Identificação", TEXTO),
        *(primeira or (Propriedade("espessura", "Espessura", "Chapa", NUMERO, grandeza="comprimento_armadura", minimo=1.0, maximo=300.0, casas=2,
                    ajuda="Comerciais: " + ", ".join(f"{t:g}".replace(".", ",") for t in CHAPAS_COMERCIAIS) + " mm"),)),
        *lados,
        aco,
        Propriedade("posicao", "Posição", "Chapa", ESCOLHA, opcoes=_opcoes(POSICOES), ajuda="Da espessura, em relação ao plano em que a chapa foi lançada"),
        *([Propriedade("biseis", "Bisel da borda", "Chapa", CALCULADO, calcular=lambda o: o.get("biseis"), ajuda="O ângulo do corte com o esquadro; as medidas são as do meio da espessura")]
          if any(o.obj.biseis for o in objetos) else []),
        Propriedade("furos", "Furos", "Chapa", CALCULADO, calcular=lambda o: o.get("furos"), em_bloco=_furos_das_chapas,
                    ajuda="Os parafusos que passam pela chapa abrem os furos dela"),
        *trabalho,
        Propriedade("massa", "Massa", "Chapa", CALCULADO, calcular=lambda o: o.get("massa"), ajuda="Sem descontar os furos"),
        *fabricacao))


class AtributosChapaMetalica(_DetalheMetalico):
    tipo_titulo = "Chapa metálica"
    campo, plural = "chapas_metalicas", "chapas"                             # a cantoneira de ligação também (`perfil`)

    @property
    def retangular(self) -> bool:
        xs, ys = (sorted({round(p[k], 5) for p in self.obj.contorno}) for k in (0, 1))
        return len(self.obj.contorno) == 4 and len(xs) == len(ys) == 2 and not self.obj.dobras

    def _lado(self, chave: str) -> float:
        cs = [p[("largura", "altura").index(chave)] for p in self.obj.contorno]
        return round(1000.0 * (max(cs) - min(cs)), 3)

    def texto_do_lado(self, chave: str) -> str:
        return f"{formatar_numero(self._lado(chave), 1)} mm"

    def get(self, chave: str, padrao: Any = None) -> Any:
        from estructo.geometria.pecas_de_aco import com_os_oblongos, escareados_da_chapa, furos_da_chapa
        from estructo.modelo import pecas_soldadas as ps
        if chave in ("largura", "altura"):
            return self._lado(chave)
        if chave == "dobrada":
            return f"{formatar_numero(1000 * self.obj.aba, 1)} mm" if self.obj.aba else "—"
        if chave == "massa":
            return f"{formatar_numero(ps.massa(self.edificio, ps.CHAPA, self.obj), 2)} kg"
        if chave == "biseis":
            return ", ".join(f"{formatar_numero(abs(g), 1)}°" for _k, g in self.obj.biseis) or "—"
        if chave == "furos":
            return str(len(furos_da_chapa(self.edificio, self.obj)) + len(com_os_oblongos(self.edificio, self.obj).oblongos) or "—")
        if chave == "dobras":
            return "; ".join(f"{formatar_numero(d[4], 0 if d[4] == int(d[4]) else 1)}° R{formatar_numero(d[5], 0 if d[5] == int(d[5]) else 1)}" for d in self.obj.dobras) or "—"
        if chave == "bordas":
            por = Counter((a, nariz, face) for _k, a, nariz, face in self.obj.bordas)
            return "; ".join(f"{n} {'lado' if n == 1 else 'lados'}, {a:g}°, nariz {nariz:g}, {face.lower()}".replace(".", ",") for (a, nariz, face), n in por.items()) or "—"
        if chave == "oblongos":
            por = Counter((d, comp) for _x, _y, d, comp, _g in com_os_oblongos(self.edificio, self.obj).oblongos)
            return "; ".join(f"{n} de {d:g} × {comp:g} mm".replace(".", ",") for (d, comp), n in por.items()) or "—"
        if chave == "escareados":
            por = Counter((boca, angulo, face) for _x, _y, _d, boca, angulo, face in escareados_da_chapa(self.edificio, self.obj))
            return "; ".join(f"{n} de {boca:g} mm × {angulo:g}°, {face.lower()}".replace(".", ",") for (boca, angulo, face), n in por.items()) or "—"
        if chave == "classe":
            return ps.classe(self.edificio, self.obj.id)
        if chave == "conjunto":
            return _conjunto_da_peca(self.edificio, self.obj.id)
        return getattr(self.obj, chave, padrao)

    def campos_de(self, alteracoes: dict) -> dict:
        campos = {c: v for c, v in alteracoes.items() if c in ("nome", "espessura", "aco", "posicao")}
        if self.retangular and {"largura", "altura"} & set(alteracoes):
            # cresce para os dois lados: a chapa fica com o centro no lugar, e a dobrada, com a dobra
            k = [alteracoes.get(c, self._lado(c)) / self._lado(c) for c in ("largura", "altura")]
            meio = [(min(p[i] for p in self.obj.contorno) + max(p[i] for p in self.obj.contorno)) / 2 for i in (0, 1)]
            if self.obj.aba:
                meio[0] = 0.0
            campos["contorno"] = [tuple(round(meio[i] + (p[i] - meio[i]) * k[i], 6) for i in (0, 1)) for p in self.obj.contorno]
        return campos


LIVRE = "Livre"                                          # AS.7e: os lugares não fazem nenhuma das distribuições
_ROTULOS_DA_DISTRIBUICAO = {
    "linhas": "Linhas", "colunas": "Colunas", "passo_v": "Entre linhas", "passo_h": "Entre colunas", "borda_v": "Borda na vertical", "borda_h": "Borda na horizontal",
    "sentido": "Para", "medida": "Medida dada", "largura": "Largura do retângulo", "altura": "Altura do retângulo", "quantidade": "Quantidade",
    "circulo": "Diâmetro do círculo", "inicio": "Ângulo do primeiro", "abertura": "Ângulo total"}
_AJUDA_DA_DISTRIBUICAO = {
    "medida": "A outra sai do tamanho do retângulo", "circulo": "O que passa pelo centro dos furos", "abertura": "Do primeiro ao último; 360° é a volta inteira",
    "inicio": "A partir da horizontal da vista em que o grupo foi lançado", "sentido": "Para onde as linhas e as colunas crescem, a partir do canto",
    "linhas": "Na vertical da vista em que o grupo foi lançado", "colunas": "Na horizontal da vista em que o grupo foi lançado"}


_ENTRE_ELES = Propriedade("dist_entre_eles", "Menor distância", "Distribuição", CALCULADO, calcular=lambda o: o.get("dist_entre_eles") or "—",
                          ajuda="Entre os centros dos dois mais próximos")


def _da_distribuicao(objetos) -> tuple[Propriedade, ...]:
    """AS.7e: os campos do arranjo em uso, quando é o mesmo em todos. O grupo que uma ligação criou só mostra: ele muda nos valores dela."""
    from estructo.aplicacoes import distribuicao_de_furos as df
    from estructo.aplicacoes import lancar_pecas as lp
    if not {o.obj.id for o in objetos}.isdisjoint(i for x in objetos[0].edificio.ligacoes_metalicas for i in x.criadas.values()):
        return (Propriedade("dist_da_ligacao", "Distribuição", "Distribuição", CALCULADO, calcular=lambda o: o.get("dist_da_ligacao"),
                            ajuda="Muda nos valores da ligação"),)
    ds = [o.distribuicao for o in objetos]
    livre = ((LIVRE, LIVRE),) if None in ds else ()
    saida = [Propriedade("dist_arranjo", "Distribuição", "Distribuição", ESCOLHA, opcoes=(*livre, *_opcoes(lp.ARRANJOS)),
                         ajuda="O centro do grupo fica no lugar; no arranjo a partir do canto, o canto")]
    if None in ds or len({d["arranjo"] for d in ds}) > 1 or len({d.get("medida") for d in ds}) > 1:
        return (*saida, _ENTRE_ELES)
    for c in df.em_uso(ds[0]):
        opcoes = {"sentido": lp.SENTIDOS, "medida": lp.MEDIDAS_DO_RETANGULO}.get(c)
        if opcoes:
            tipo = {"tipo": ESCOLHA, "opcoes": _opcoes(opcoes)}
        elif c in ("linhas", "colunas", "quantidade"):
            tipo = {"tipo": NUMERO, "grandeza": "adimensional", "casas": 0, "minimo": 2.0 if c == "quantidade" else 1.0, "maximo": 100.0 if c == "quantidade" else 50.0}
        elif c in ("inicio", "abertura"):
            limites = {"minimo": math.radians(1.0), "maximo": 2 * math.pi + 1e-9} if c == "abertura" else {}
            tipo = {"tipo": NUMERO, "grandeza": "angulo", "casas": 1, **limites}
        else:
            tipo = {"tipo": NUMERO, "grandeza": "comprimento_armadura", "casas": 1, "minimo": 0.0, "minimo_inclusivo": c.startswith("borda"), "maximo": 100000.0}
        saida.append(Propriedade(f"dist_{c}", _ROTULOS_DA_DISTRIBUICAO[c], "Distribuição", ajuda=_AJUDA_DA_DISTRIBUICAO.get(c, ""), **tipo))
    return (*saida, _ENTRE_ELES)


def descricao_parafusos_metalicos(objetos) -> DescricaoObjeto:
    from estructo.aco.fabricacao import PARAFUSOS
    from estructo.modelo.ligacoes_modelo import CLASSES, CLASSES_DE_CHUMBADOR
    from estructo.modelo.pecas_soldadas import CHUMBADORES, FURO, PARAFUSO
    prontas = CLASSES_DE_CHUMBADOR if all(o.obj.chumbador for o in objetos) else CLASSES
    classes = dict.fromkeys((*prontas, *(o.obj.classe for o in objetos)))
    tipo = Propriedade("objeto", "Tipo", "Identificação", ESCOLHA, opcoes=_opcoes((FURO, PARAFUSO, *CHUMBADORES)),
                       ajuda="Furo, parafuso ou chumbador nos mesmos lugares")          # AS.7d
    distribuicao = _da_distribuicao(objetos)
    furo = Propriedade("largura_do_furo", "Diâmetro do furo", "Furos", NUMERO, grandeza="comprimento_armadura", minimo=3.0, maximo=500.0, casas=1)
    if all(o.obj.so_furo for o in objetos):
        return DescricaoObjeto("Furos", "parafusos", (
            Propriedade("nome", "Nome", "Identificação", TEXTO), tipo, furo,
            Propriedade("quantidade", "Quantidade", "Furos", CALCULADO, calcular=lambda o: str(len(o.obj.lugares))),
            Propriedade("presas", "Nas peças", "Furos", CALCULADO, calcular=lambda o: o.get("presas")),
            Propriedade("oblongos", "Oblongos", "Furos", CALCULADO, calcular=lambda o: o.get("oblongos"), ajuda="Muda com a ferramenta «Furo oblongo»"),
            *distribuicao))
    do_chumbador = (Propriedade("embutimento", "Embutimento", "Chumbadores", NUMERO, grandeza="comprimento_armadura", minimo=30.0, maximo=5000.0, casas=0),
                    Propriedade("graute", "Graute", "Chumbadores", NUMERO, grandeza="comprimento_armadura", minimo=0.0, maximo=1000.0, casas=0)
                    ) if all(o.obj.chumbador for o in objetos) else ()
    return DescricaoObjeto("Parafusos", "parafusos", (
        Propriedade("nome", "Nome", "Identificação", TEXTO), tipo, furo, *do_chumbador,
        Propriedade("diametro", "Diâmetro", "Parafusos", ESCOLHA, opcoes=_opcoes(PARAFUSOS)),
        Propriedade("classe", "Classe", "Parafusos", ESCOLHA, opcoes=_opcoes(classes)),
        Propriedade("quantidade", "Quantidade", "Parafusos", CALCULADO, calcular=lambda o: str(len(o.obj.lugares))),
        Propriedade("comprimentos", "Comprimento", "Parafusos", CALCULADO, calcular=lambda o: o.get("comprimentos"),
                    em_bloco=lambda os: _dos_parafusos(os, "comprimentos"), ajuda="O comercial que serve à espessura das peças presas"),
        Propriedade("presas", "Prendem", "Parafusos", CALCULADO, calcular=lambda o: o.get("presas"),
                    em_bloco=lambda os: _dos_parafusos(os, "presas")),
        Propriedade("oblongos", "Furos oblongos", "Parafusos", CALCULADO, calcular=lambda o: o.get("oblongos"),
                    ajuda="As peças em que o furo destes parafusos é oblongo. Muda com a ferramenta «Furo oblongo»"),
        *distribuicao))


class AtributosParafusosMetalicos(_DetalheMetalico):
    tipo_titulo = "Parafusos"
    campo, plural = "parafusos_metalicos", "grupos de parafusos"

    @functools.cached_property
    def distribuicao(self) -> dict | None:                   # AS.7e
        from estructo.aplicacoes import distribuicao_de_furos as df
        return df.atual(self.edificio, self.obj)

    def get(self, chave: str, padrao: Any = None) -> Any:
        if chave == "dist_da_ligacao":
            from estructo.aplicacoes import distribuicao_de_furos as df
            ligacao = df.da_ligacao(self.edificio, self.obj.id)
            return f"da ligação {ligacao.nome}" if ligacao is not None else (self.distribuicao or {}).get("arranjo", LIVRE)
        if chave == "dist_entre_eles":
            from estructo.aplicacoes import distribuicao_de_furos as df
            return df.entre_eles(self.obj)
        if chave.startswith("dist_"):
            c = chave.removeprefix("dist_")
            valor = (self.distribuicao or {"arranjo": LIVRE}).get(c, padrao)
            if valor is None or isinstance(valor, str) or c in ("linhas", "colunas", "quantidade"):
                return valor
            return math.radians(valor) if c in ("inicio", "abertura") else round(1000.0 * valor, 4)
        if chave == "objeto":
            return self.obj.tipo
        if chave == "oblongos":
            from estructo.modelo import pecas_soldadas as ps
            from estructo.unidades import formatar_numero
            todas = ps.pecas(self.edificio)
            return "; ".join(f"{todas[i][1].nome}: {formatar_numero(c, 0 if c == int(c) else 1)} mm a {90 if a else 0}°"
                             for i, c, a in self.obj.oblongos if i in todas) or "nenhum"
        if chave in ("comprimentos", "presas"):
            return _dos_parafusos([self], chave)[0]
        return getattr(self.obj, chave, padrao)

    def campos_de(self, alteracoes: dict) -> dict:
        from estructo.aplicacoes.lancar_pecas import mudar_o_tipo
        campos = {c: v for c, v in alteracoes.items() if c in ("nome", "diametro", "classe", "embutimento", "graute")}
        if "largura_do_furo" in alteracoes:
            campos["furo"] = alteracoes["largura_do_furo"]
        return campos | (mudar_o_tipo(self.obj, alteracoes["objeto"], campos) if alteracoes.get("objeto", self.obj.tipo) != self.obj.tipo else {})

    @classmethod
    def comando(cls, edificio, objetos, alteracoes: dict):
        """AS.7e: com a distribuição, as bocas escareadas das chapas acompanham os furos, na mesma ação do desfazer."""
        from estructo.aplicacoes import distribuicao_de_furos as df
        from estructo.modelo import comandos as cm
        pedida = {}
        for chave, v in alteracoes.items():
            if chave.startswith("dist_") and v != LIVRE:
                c = chave.removeprefix("dist_")
                pedida[c] = v if isinstance(v, str) or c in ("linhas", "colunas", "quantidade") else math.degrees(v) if c in ("inicio", "abertura") else v / 1000.0
        if "arranjo" in pedida:                              # com outro arranjo, os campos do anterior já não valem
            pedida = {c: v for c, v in pedida.items() if c == "arranjo" or c in df.CAMPOS[pedida["arranjo"]]}
        if not pedida:
            return super().comando(edificio, objetos, alteracoes)
        alterados, mudados = [], []
        for o in objetos:
            campos = o.campos_de(alteracoes)
            nova = df.nova(edificio, o.obj, pedida, dataclasses.replace(o.obj, **campos))
            if nova:
                mudados.append((o.obj, nova["lugares"]))
            if campos or nova:
                alterados += cm.alterar(edificio, o.obj.id, **campos, **nova).alterados
        alterados += df.entradas_das_bocas(edificio, mudados)
        nome = objetos[0].obj.nome if len(objetos) == 1 else f"{len(objetos)} {cls.plural}"
        return cm.Diferenca(f"Alterar {nome}", edificio.id, alterados=tuple(alterados)) if alterados else None


class AtributosViga(_NaOcorrencia, _ComFlambagem):
    tipo_titulo = "Viga"

    def __init__(self, viga: el.Viga, pavimento: Pavimento | None = None) -> None:
        self.viga, self.pavimento = viga, pavimento

    @staticmethod
    def ocultos_para(valores: dict[str, Any]) -> set[str]:
        """PRE.4b: as medidas que a seção escolhida na tela não usa, e a peça inteira na viga moldada no local."""
        from estructo.geometria import secoes_pecas as sp
        if "perfil_familia" in valores:
            do_perfil = _ocultos_pelo_perfil(valores)
            if "moldada_no_local" not in valores:
                return do_perfil
            familia = valores["perfil_familia"]                    # D-4611, no misto: a viga de aço também não tem os campos da peça
            sem_perfil = {k: v for k, v in valores.items() if k != "perfil_familia"}
            return do_perfil | (set(el.VIGA_PECA) if isinstance(familia, str) and familia else AtributosViga.ocultos_para(sem_perfil))
        if valores.get("moldada_no_local") is True:
            return set(el.VIGA_PECA)
        usa = sp.MEDIDAS.get(valores.get("secao_peca"))
        if usa is None:                            # vários valores: mostra tudo
            return set()
        return {k for k in el.VIGA_PECA if k.startswith("peca_") and k.removeprefix("peca_") not in usa}

    def _elemento(self):
        return self.viga

    def _digitados(self) -> dict:
        return self.viga.flambagem

    def titulos_em_uso(self) -> list[str]:
        """Vigas numeram por planta, como no TQS."""
        return [v.nome for v in self.pavimento.vigas] if self.pavimento else [self.viga.nome]

    def get(self, chave: str, padrao: Any = None) -> Any:
        lido = self._ler_na_ocorrencia(chave)
        if chave == "perfil_familia":
            return _familia_do_perfil(self)
        if chave in CAMPOS_FLAMBAGEM:
            return self._ler_flambagem(chave)
        return getattr(self.viga, chave, padrao) if lido is _NADA else lido

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    @staticmethod
    def por_estado(chaves) -> bool:
        """MET.20b: trocar o perfil muda também b e h: desfaz pelo instantâneo."""
        return any(c.startswith("perfil") for c in chaves)

    def estado(self) -> tuple:
        return self.viga.b, self.viga.h, self.viga.perfil

    def restaurar(self, estado: tuple) -> None:
        self.viga.b, self.viga.h, self.viga.perfil = estado

    def __setitem__(self, chave: str, valor: Any) -> None:
        if chave in CAMPOS_FLAMBAGEM:
            chave, valor = "flambagem", _com_flambagem(self.viga.flambagem, {chave: valor})
        if chave == "perfil_familia":                     # MET.20b
            chave, valor = "perfil", _perfil_da_familia(self, valor)
        setattr(self.viga, chave, valor)
        el.sincronizar_perfil(self.viga)


# --- criação por dados (o lançamento gráfico entra no G05A) ----------------------------------
def novo_pilar(edificio: Edificio, padroes: list[PadraoTitulo] | None = None) -> el.Pilar:
    """Pilar com seção padrão, nascendo na planta mais baixa e chegando à mais alta (D-590: cada lance fica na planta a
    que chega, como no TQS); com uma planta só, nasce e morre nela."""
    plantas = sorted(edificio.pavimentos, key=lambda p: p.cota)
    pilar = el.Pilar(nome=proximo_titulo(padrao_do_tipo(padroes or [], "Pilar"), [p.nome for p in edificio.pilares]),
                     moldada_no_local=e_misto(edificio))          # D-4611
    if edificio.pilares:                 # 10/11/2026 (C-01): o pilar do painel nasce 1 m à direita das seções, sem encostar
        from estructo.geometria.solidos import contorno_do_pilar
        xs = [p.x for p in edificio.pilares]
        for p in edificio.pilares:
            for lance in p.lances:
                try:
                    xs += [c[0] for c in contorno_do_pilar(p, lance)]
                except (TypeError, ValueError):
                    pass
        pilar.x = max(xs) + 1.0          # a seção padrão (20 × 40) tem meia diagonal bem menor que 1 m
    if plantas:
        pilar.nasce_pavimento_id = plantas[0].id
        pilar.morre_pavimento_id = plantas[-1].id       # chega ao nível mais alto (D-590)
        el.sincronizar_lances(edificio, pilar)
    return pilar


def nova_viga(pavimento: Pavimento, padroes: list[PadraoTitulo] | None = None, edificio: Edificio | None = None) -> el.Viga:
    """Viga com seção padrão; a numeração segue a do TQS por planta (V1, V2…)."""
    return el.Viga(nome=proximo_titulo(padrao_do_tipo(padroes or [], "Viga"), [v.nome for v in pavimento.vigas]),
                   moldada_no_local=e_misto(edificio))


# --- PS.3b: parede de concreto e piscina (pedido do Eng. Rodrigo, 28/11/2026) ----------------------------------------
AJUDA_ALTURA_PAREDE = ("Do topo da parede à <b>face inferior</b> da laje de fundo em que ela se apoia (a parede inclui "
                       "a espessura da laje, como a viga inclui a da laje). <b>Na piscina</b>, a parede acompanha a "
                       "laje de fundo que está embaixo dela, trecho a trecho, e esta altura não vale: lance o perímetro "
                       "e as divisórias e dê o nível do fundo pelo rebaixo das lajes.")
AJUDA_PISCINA = ("A piscina é o conjunto calculado junto: as paredes e as lajes de fundo (o desnível é o rebaixo da "
                 "laje), as escadas e os enchimentos (objetos de volumetria com peso específico, como bancos). Use "
                 "<b>Criar piscina</b> com a seleção. O solo herda o empuxo do edifício; um campo vazio herda.")
AJUDA_ELEVADA = ("Piscina sobre a estrutura (cobertura, pavimento). O fundo e as paredes são calculados em cascas "
                 "apoiadas nos eixos das vigas e nos pilares do pavimento que passam embaixo do fundo, sem solo; as "
                 "reações (peso próprio e água) vão às vigas e aos pilares do edifício como cargas, e o fundo sai da "
                 "grelha do pavimento.")
AJUDA_BORDA_INFINITA = ("Parede por cima da qual a água verte para a calha. Ela separa o nível do tanque (no topo "
                        "dela, menos a folga) do da calha (no extravasor da calha). Sem a marca, uma parede com água "
                        "dos dois lados (prainha, banco) fica submersa e não define o nível.")
DESCRICAO_PAREDE = DescricaoObjeto("Parede de concreto", "parede_piscina", (
    Propriedade("nome", "Nome", "Identificação", TEXTO),
    Propriedade("piscina", "Piscina", "Identificação", CALCULADO, calcular=lambda o: o.get("piscina")),
    _medida("espessura", "Espessura"),
    Propriedade("altura", "Altura (topo à face inferior da laje)", "Seção", NUMERO, grandeza="comprimento", minimo=0.0,
                minimo_inclusivo=False, casas=3, ajuda=AJUDA_ALTURA_PAREDE),
    Propriedade("dfs", "DFS (desnível do topo)", "Seção", NUMERO, grandeza="dimensao_secao", casas=1,
                ajuda=AJUDA_DESNIVEL, figura="desnivel"),
    Propriedade("comprimento", "Comprimento da linha média", "Seção", CALCULADO, calcular=lambda o: o.get("comprimento")),
    Propriedade("borda_infinita", "Borda infinita (vertedouro para a calha)", "Água", ESCOLHA, opcoes=SIM_NAO,
                ajuda=AJUDA_BORDA_INFINITA),
    Propriedade("fck", "fck diferenciado", "Detalhamento", NUMERO, grandeza="resistencia", minimo=20.0,
                obrigatorio=False),
))
CALCULADOS_PAREDE = ("piscina", "comprimento")


class AtributosParede:
    """PS.3b: adaptador do painel da parede; aplica pelo comando de domínio `alterar` (diferença e desfazer)."""
    tipo_titulo = "Parede"
    dominio = True
    lista = "paredes"

    def __init__(self, parede, pavimento: Pavimento | None = None, edificio: Edificio | None = None) -> None:
        self.obj, self.pavimento, self.edificio = parede, pavimento, edificio

    def titulos_em_uso(self) -> list[str]:
        return [x.nome for x in self.pavimento.paredes] if self.pavimento else [self.obj.nome]

    def get(self, chave: str, padrao: Any = None) -> Any:
        p = self.obj
        if chave == "piscina":
            dona = [x.nome for x in (self.pavimento.piscinas if self.pavimento else []) if p.id in x.paredes]
            return ", ".join(dona) or "Nenhuma (use Criar piscina)"
        if chave == "comprimento":
            L = sum(math.dist(a, b) for a, b in zip(p.pontos, p.pontos[1:]))
            return f"{L:.2f} m".replace(".", ",")
        return getattr(p, chave, padrao)

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    def campos_do_dominio(self, alteracoes: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in alteracoes.items() if k not in CALCULADOS_PAREDE}


def _herda(chave: str, rotulo: str, grandeza: str, casas: int = 2, **k) -> Propriedade:
    return Propriedade(chave, rotulo, "Solo (vazio = o do edifício)", NUMERO, grandeza=grandeza, casas=casas,
                       obrigatorio=False, ajuda=AJUDA_PISCINA, **k)


DESCRICAO_PISCINA = DescricaoObjeto("Piscina", "piscina", (
    Propriedade("nome", "Nome", "Identificação", TEXTO),
    Propriedade("composicao", "Elementos", "Identificação", CALCULADO, calcular=lambda o: o.get("composicao"),
                ajuda=AJUDA_PISCINA),
    Propriedade("elevada", "Elevada (sobre vigas e pilares)", "Identificação", ESCOLHA, opcoes=SIM_NAO,
                ajuda=AJUDA_ELEVADA),
    Propriedade("folga_agua", "Folga do extravasor (água abaixo do topo)", "Água", NUMERO, grandeza="dimensao_secao",
                minimo=0.0, casas=1),
    Propriedade("desnivel_terreno", "Terreno abaixo da planta", "Solo (vazio = o do edifício)", NUMERO,
                grandeza="comprimento", casas=3),
    _herda("nivel_agua_externo", "Nível do lençol (cota)", "comprimento", casas=3),
    _herda("gama", "γ (peso específico natural)", "peso_especifico", minimo=0.0, minimo_inclusivo=False),
    _herda("gama_sat", "γsat (peso específico saturado)", "peso_especifico", minimo=0.0, minimo_inclusivo=False),
    _herda("phi", "φ' (ângulo de atrito efetivo)", "angulo", casas=1, minimo=0.0, maximo=_ANGULO_MAXIMO),
    _herda("sobrecarga", "q (sobrecarga no terreno)", "pressao", minimo=0.0),
    Propriedade("tensao_admissivel", "σadm do solo de fundação", "Solo de fundação", NUMERO, grandeza="pressao",
                minimo=0.0, minimo_inclusivo=False),
    Propriedade("kv", "kv em kN/m³ (vazio = Bowles, 40·FS·σadm)", "Solo de fundação", NUMERO, grandeza="adimensional",
                minimo=0.0, minimo_inclusivo=False, casas=0, obrigatorio=False),
    Propriedade("fck", "fck diferenciado", "Detalhamento", NUMERO, grandeza="resistencia", minimo=20.0,
                obrigatorio=False),
))
CALCULADOS_PISCINA = ("composicao", "situacao")
AJUDA_RESERVATORIO = ("Reservatório de concreto do edifício. As medidas em planta, as células e as barras se mudam na "
                      "<b>calculadora de reservatórios</b> (Geotecnia › Piscinas › Calcular), que grava aqui; as paredes "
                      "e a laje de fundo também são elementos da planta. O detalhamento sai no processamento global.")
AJUDA_TAMPA = ("Espessura da laje de tampa; zero deixa o reservatório aberto. A defasagem é a borda das paredes que "
               "passa acima da tampa.")
_DA_PISCINA = {p.chave: p for p in DESCRICAO_PISCINA.propriedades}
DESCRICAO_RESERVATORIO = DescricaoObjeto("Reservatório", "piscina", (
    _DA_PISCINA["nome"],
    Propriedade("situacao", "Situação (pelas cotas)", "Identificação", CALCULADO,
                calcular=lambda o: o.get("situacao"), ajuda=AJUDA_RESERVATORIO),
    Propriedade("composicao", "Elementos", "Identificação", CALCULADO, calcular=lambda o: o.get("composicao"),
                ajuda=AJUDA_RESERVATORIO),
    Propriedade("elevada", "Suspenso (sobre vigas e pilares)", "Identificação", ESCOLHA, opcoes=SIM_NAO,
                ajuda=AJUDA_ELEVADA),
    Propriedade("tampa_espessura", "Espessura da tampa (0 = aberto)", "Tampa e fundo", NUMERO,
                grandeza="dimensao_secao", minimo=0.0, casas=1, ajuda=AJUDA_TAMPA),
    Propriedade("tampa_defasagem", "Tampa abaixo do topo das paredes", "Tampa e fundo", NUMERO,
                grandeza="dimensao_secao", minimo=0.0, casas=1, ajuda=AJUDA_TAMPA),
    Propriedade("misula", "Mísulas (cateto; 0 = sem)", "Tampa e fundo", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                casas=1),
    Propriedade("sobrecarga_tampa", "Sobrecarga na tampa", "Tampa e fundo", NUMERO, grandeza="pressao", minimo=0.0),
    Propriedade("sobrecarga_fundo", "Sobrecarga no fundo (vazio)", "Tampa e fundo", NUMERO, grandeza="pressao",
                minimo=0.0),
    *(p for p in DESCRICAO_PISCINA.propriedades if p.chave not in ("nome", "composicao", "elevada")),
))


def descricao_da_piscina(objetos) -> DescricaoObjeto:
    """RS.4: o painel do reservatório quando todos os escolhidos são reservatórios; senão, o da piscina."""
    from estructo.modelo.piscinas import eh_reservatorio
    return DESCRICAO_RESERVATORIO if objetos and all(map(eh_reservatorio, objetos)) else DESCRICAO_PISCINA


class AtributosPiscina:
    """PS.3b: adaptador do painel da piscina; aplica pelo comando de domínio `alterar`."""
    tipo_titulo = "Piscina"
    dominio = True
    lista = "piscinas"

    def __init__(self, piscina, pavimento: Pavimento | None = None, edificio: Edificio | None = None) -> None:
        self.obj, self.pavimento, self.edificio = piscina, pavimento, edificio

    def titulos_em_uso(self) -> list[str]:
        return [x.nome for x in self.pavimento.piscinas] if self.pavimento else [self.obj.nome]

    def get(self, chave: str, padrao: Any = None) -> Any:
        p = self.obj
        if chave == "situacao":
            from estructo.modelo.piscinas import situacao
            return situacao(p, self.pavimento) if self.pavimento else ""
        if chave == "composicao":
            return (f"{len(p.paredes)} parede(s), {len(p.lajes)} laje(s), {len(p.escadas)} escada(s), "
                    f"{len(p.enchimentos)} enchimento(s)")
        return getattr(p, chave, padrao)

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    def campos_do_dominio(self, alteracoes: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in alteracoes.items() if k not in CALCULADOS_PISCINA}
