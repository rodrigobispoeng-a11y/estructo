"""Abas da estrutura metálica na etapa Modelo (IU.RM1, pedido do Eng. Rodrigo de 26/12/2026). Sem Qt.

O comando novo da metálica continua declarado no grupo «Aço» de `e02_modelo.py`; aqui se diz só em que aba e grupo ele
aparece e com que tamanho. Comando declarado e ausente do arranjo cai em «Outras ferramentas», para nenhum sumir; id do
arranjo ainda não declarado é ignorado, porque as frentes chegam à main em qualquer ordem (D-3560).
"""
from __future__ import annotations

from dataclasses import replace

from estructo_ui.ribbon_dados import GRANDE, PEQUENO, AbaRibbon, Etapa, GrupoRibbon

GRUPO_DECLARADO = "Aço"
GRUPOS_DECLARADOS = (GRUPO_DECLARADO, "Cargas na estrutura")   # o segundo vem das cargas em nó, barra e plano (MET.35)
OUTRAS = "Outras ferramentas"

# aba → grupo → ids na ordem da tela; «*» marca o botão grande e «=» a cópia de um comando que mora em outra aba
ARRANJO: dict[str, dict[str, tuple[str, ...]]] = {
    "Estrutura metálica": {
        "Lançar": ("*metalica.nos_e_barras", "*metalica.vista_trabalho", "metalica.tirante", "=modelagem.pilar", "=modelagem.viga"),
        "Cobertura": ("*metalica.tesoura", "metalica.tercas", "metalica.correntes", "metalica.maos_francesas",
                      "metalica.contraventamento_cobertura", "metalica.abertura_cobertura"),
        "Pilares e paredes": ("*metalica.fechamento", "metalica.abertura", "metalica.contraventamento",
                              "metalica.pilar_trelicado"),
        "Telhas, pisos e escadas": ("metalica.telhas", "metalica.telhas_parede", "metalica.steel_deck", "metalica.laje_mista", "metalica.abertura_piso",
                                    "metalica.piso", "metalica.guarda_corpo", "metalica.escada", "metalica.escada_lu",
                                    "metalica.escada_central", "metalica.escada_marinheiro", "metalica.escada_helicoidal"),
        "Perfis": ("*metalica.posicao", "metalica.curvar", "metalica.agrupar", "metalica.desagrupar", "=projeto.perfis_e_materiais"),
        "Cargas na estrutura": ("*metalica.carga_barra", "metalica.carga_no", "metalica.carga_plano", "metalica.editar_carga",
                                "metalica.tabela_cargas"),
        "Modificar": ("=editar.mover", "=editar.copiar", "=editar.espelhar", "=editar.dividir", "=editar.unir",
                      "=editar.ajustar_ponta", "=editar.cortar"),
    },
    "Ligações e fabricação": {
        "Ligações": ("*metalica.ligacoes_projeto", "*metalica.ligacoes_categoria", "*metalica.ligacoes", "metalica.importar_ligacoes",
                     "metalica.biblioteca_ligacoes"),
        "Soldas": ("metalica.soldar", "metalica.separar"),
        "Conjuntos": ("metalica.selecionar_conjunto", "metalica.isolar_conjunto", "metalica.ocultar_conjunto",
                      "metalica.reexibir_pecas"),
        "Verificar": ("*metalica.conferir_modelo",),
        "Peças": ("*metalica.pecas_conjuntos", "*metalica.numerar", "metalica.listas", "metalica.lista_chapas"),
        "Pranchas e fábrica": ("*metalica.vistas_desenho", "*metalica.detalhar_selecao", "*metalica.exportar_cnc"),
    },
}


def organizar(etapa: Etapa, *outras: Etapa) -> Etapa:
    """A etapa com os `GRUPOS_DECLARADOS` da primeira aba distribuídos nas abas do `ARRANJO`, logo depois dela. As cópias vêm das
    demais abas dela e das etapas `outras`."""
    primeira, *demais = etapa.abas
    declarados = {i.id: i for g in primeira.grupos if g.nome in GRUPOS_DECLARADOS for i in g.itens}
    primeira = replace(primeira, grupos=tuple(g for g in primeira.grupos if g.nome not in GRUPOS_DECLARADOS))
    de_outras = {i.id: i for a in (primeira, *demais, *(b for e in outras for b in e.abas)) for g in a.grupos for i in g.itens}
    faltam, abas = dict(declarados), []
    for nome, arranjo in ARRANJO.items():
        grupos, copias = [], set()
        for grupo, entradas in arranjo.items():
            itens = []
            for entrada in entradas:
                id_ = entrada.lstrip("*=")
                copia = entrada.startswith("=")
                item = (de_outras if copia else declarados).get(id_)
                if item is None:
                    continue
                itens.append(replace(item, tamanho=GRANDE if entrada.startswith("*") else PEQUENO))
                faltam.pop(id_, None)
                if copia:
                    copias.add(id_)
            if itens:
                grupos.append(GrupoRibbon(grupo, tuple(itens)))
        abas.append(AbaRibbon(nome, tuple(grupos), copias=frozenset(copias)))
    if faltam:
        sobra = GrupoRibbon(OUTRAS, tuple(replace(i, tamanho=PEQUENO) for i in faltam.values()))
        abas[0] = replace(abas[0], grupos=abas[0].grupos + (sobra,))
    return replace(etapa, abas=(primeira, *abas, *demais))
