"""Dicas dos botões: Ver, Abas contextuais (I2 da revisão do código, 10/12/2026: um arquivo por
etapa; `dicas_botoes.DICAS_BOTOES` junta todos)."""
from __future__ import annotations

from estructo.estilo3d import EXIBICOES

DICAS = {
    # --- Ver ------------------------------------------------------------------------------------------------------
    "ver.vista3d_janela": "Abre a vista 3D numa janela separada, para outro monitor.",
    "ver.vista3d": "Mostra a vista 3D do modelo ao lado da planta.",
    "ver.cortes": 'Menu dos cortes da planta: cria um corte novo ou mostra um corte existente no 3D.',
    "ver.isolar": 'Menu para isolar a seleção, ocultar a seleção ou mostrar tudo de novo.',
    "ver.layers": "Abre a caixa de layers: oculta, isola, congela ou bloqueia por tipo de elemento.",
    "ver.visibilidade": "O que cada vista mostra: tipos de elemento, camadas e filtros.",
    "ver.parametros": "Modelos de vista: conjuntos prontos de visibilidade e estilo para aplicar às vistas.",
    "ver.chamada": 'Clique a ponta da chamada (no trecho detalhado) e depois o centro da marca; o número segue o último.',
    "ver.estilos_plotagem": "Cor e espessura de impressão de cada elemento na vista.",
    **{f"ver.exibicao_{k}": f"3D: {dica[0].lower()}{dica[1:]}." for k, (_rotulo, dica) in EXIBICOES.items()},
    "ver.distancia": "Clique dois pontos: mostra a distância, os deltas e o ângulo.",
    "ver.area": "Selecione antes os elementos (pilares, vigas, lajes, fundações): mostra a área em planta e o centro de gravidade de cada um.",
    "ver.inercia": 'Clique os vértices do contorno e Enter (dois cantos e Enter: retângulo); área, CG e inércias aparecem numa janela.',
    # --- Abas contextuais -----------------------------------------------------------------------------------------
    "edificio.editar": "Abre os dados do edifício escolhido.",
    "pavimento.editar": "Abre a lista de pavimentos do edifício (níveis, pés-direitos, repetições).",
    "pavimento.tornar_atual": "Torna o pavimento escolhido a planta de trabalho.",
    "material.editar": "Abre o material escolhido para editar.",
    "secao.editar": "Abre a seção escolhida para editar.",
    "vigas.editar": "Abre os dados da viga escolhida.",
    "vigas.apoios": 'Em cada encontro de vigas sem pilar, diga qual viga apoia em qual.',
    "pilares.editar": "Abre os dados do pilar escolhido.",
    "pilares.nascer_morrer": "Pavimentos onde o pilar escolhido nasce e morre.",
    "lajes.editar": "Abre os dados da laje escolhida.",
    "lajes.aberturas": "Desenhe uma abertura na laje escolhida.",
    "colocar.pilar.ponto": "Cada clique lança um pilar no ponto. Esc sai.",
    "colocar.pilar.janela": 'Clique dois cantos opostos: um pilar em cada cruzamento de eixos dentro da janela que ainda não tem pilar.',
    "colocar.viga.linha": "Clique o início e o fim: uma viga por par de cliques.",
    "colocar.viga.cadeia": "Cada clique é um vértice; as vigas seguem encadeadas até o Enter.",
    "colocar.laje.contorno": "Clique os vértices do contorno da laje; Enter fecha.",
    "colocar.laje.ponto_interno": "Clique dentro do contorno formado pelas vigas: a laje ocupa a região.",
    "colocar.laje.retangulo": "Clique dois cantos opostos: a laje é o retângulo.",
}
