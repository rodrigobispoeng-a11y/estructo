"""P.7q: o multiplicador dos detalhes iguais ao lado do nome, como nas pranchas do escritório. Sem Qt.

Nas referências 005 (blocos: «B11=B16» e «2X») e na prancha de escada («14X» no pavimento tipo), o número de vezes
que o detalhe se repete vem logo à direita do nome, na mesma altura de texto, na camada INDICACAO. Aqui ele vai para o
nível «Indicações» (categoria «indicacao» de `saida_folha.categoria_do_nivel`), criado no documento se faltar.
"""
from __future__ import annotations

from estructo.desenho import documento as dd
from estructo.modelo.elementos import DesenhoPlanta

N_INDICACAO = 240
NOME_NIVEL = "Indicações"
LARGURA_LETRA = 0.8               # como `sapata_desenho.LARGURA_LETRA`: largura média / altura
FOLGA_LETRAS = 2.0                # espaço entre o nome e o multiplicador, em alturas de letra


def marcar_multiplicador(doc: dd.DocumentoDesenho, vezes: int | None = None) -> bool:
    """Põe «<n>X» à direita do texto do nome do detalhe (nível «Título», texto igual a `doc.nome` ou começando por ele
    e um espaço, como o «P1=P3 Lances 1 - 8» da prancha de pilares, P.7n2). Sem repetição
    (n ≤ 1) ou sem o nome no desenho, não faz nada. Devolve se marcou."""
    n = int(vezes if vezes is not None else getattr(doc, "multiplicador", 1) or 1)
    if n <= 1:
        return False
    titulo = {nv.numero for nv in doc.niveis if nv.nome.strip().lower() in ("título", "titulo")}
    nome = next((o for o in doc.objetos if o.nivel in titulo and o.anotacao is not None
                 and o.anotacao.tipo == "Texto" and (o.anotacao.texto == doc.nome or o.anotacao.texto.startswith(doc.nome + " "))), None)
    if nome is None:
        return False
    a = nome.anotacao
    if doc.nivel(N_INDICACAO) is None:
        doc.niveis.append(dd.NivelDesenho(N_INDICACAO, NOME_NIVEL))
    mm = doc.escala / 1000.0
    # 18/12/2026 (OBRA-15, «VPROT209=VPROT21(X2)0»): a largura do nome medida na Romans, a fonte em que ele sai (lição 42
    # do HANDOFF); a estimativa de 0,8 altura por letra ficava curta nos nomes longos de letras maiúsculas
    from estructo.desenho.fonte_romans import largura_do_texto
    largura = max(largura_do_texto(a.texto, 1.0), len(a.texto) * LARGURA_LETRA)
    x = a.pontos[0][0] + (largura + FOLGA_LETRAS * LARGURA_LETRA) * a.altura_texto * mm
    # 18/12/2026 (OBRA-15, «2X0/30»): o texto que segue o nome na mesma linha (a seção «50/30» do título da viga) anda
    # para a direita do multiplicador, com a mesma folga
    fim = x + (largura_do_texto(f"{n}X", 1.0) + FOLGA_LETRAS * LARGURA_LETRA) * a.altura_texto * mm
    y0, tol = a.pontos[0][1], 0.5 * a.altura_texto * mm
    seguintes = [o for o in doc.objetos if o is not nome and o.anotacao is not None and o.anotacao.tipo == "Texto"
                 and o.anotacao.pontos and abs(o.anotacao.pontos[0][1] - y0) <= tol
                 and a.pontos[0][0] < o.anotacao.pontos[0][0] < fim]
    if seguintes:
        dx = fim - min(o.anotacao.pontos[0][0] for o in seguintes)
        for o in doc.objetos:
            if (o is not nome and o.anotacao is not None and o.anotacao.tipo == "Texto" and o.anotacao.pontos
                    and abs(o.anotacao.pontos[0][1] - y0) <= tol and o.anotacao.pontos[0][0] > a.pontos[0][0]):
                o.anotacao.pontos = [(px + dx, py) for px, py in o.anotacao.pontos]
    doc.objetos.append(dd.ObjetoDesenho(nivel=N_INDICACAO, anotacao=DesenhoPlanta(
        tipo="Texto", pontos=[(x, a.pontos[0][1])], texto=f"{n}X", altura_texto=a.altura_texto, angulo=a.angulo,
        fonte=a.fonte)))
    return True
