"""Exemplos de validação para carregar em Projeto e obra (item 8.63, pedido do engenheiro em 2026-11-03). Sem Streamlit.

Só os números de ENTRADA dos casos que os testes de validação já usam (geometria, solos, cargas), com nome genérico e a
citação curta da fonte; nada de nomes de obra, cliente, carimbo, textos ou figuras das fontes. Cada exemplo traz o
resultado de referência para conferência, o mesmo que o teste confere:

- L-INT: Domingues (1997), dissertação EESC-USP, cap. 4, item 4.1 (tests/test_oraculos.py, EXEMPLO 3);
- L-EXT: não há caso publicado validado; é o L-INT de Domingues levado à divisa (`trocar_tipologia`), sem resultado de
  livro — a nota diz isso;
- cortina: Murthy (2003), *Geotechnical Engineering*, cap. 20, Example 20.1 (tests/test_oraculos_cortina.py, EXEMPLO 1),
  com as hipóteses da fonte fixadas nos Critérios do trecho (D-137).
"""
from __future__ import annotations

import copy

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import secao as S

NOMES = {"lint": "Muro em L — L-INT", "lext": "Muro em L — L-EXT", "cortina": "Cortina de estacas em balanço"}


def _projeto(nome: str, seg: dict, L: float) -> dict:
    return dict(schema_version=P.SCHEMA_VERSION, format=P.FORMAT, name=nome, author='',
                alignment=dict(vertices=[dict(x=0., y=0.), dict(x=L, y=0.)], closed=False), segments=[seg])


def _domingues() -> dict:
    """Entradas de Domingues (1997), item 4.1, p. 62 e 70-71 (as de tests/test_oraculos._domingues)."""
    s = P.new_segment('T1', wall_height=4.45)
    s['section'].update(wall_height=4.45, t_top=.25, t_base=.25, tapered=False, base_height=.25, B=2.8, a=.7,
                        key=dict(enabled=True, width=.25, height=.40, position=2.55))
    s['soil'].update(h_soil=4.45, gamma=18., phi=30., c=0., delta=20., beta=0., q=5., h_front=.45, passive=False,
                     sigma_adm=200.)
    s['materials'].update(fck=20., fyk=500., exposure_class='I', cover_soil=.03, cover_free=.03, concrete_weight=25.)
    s['criteria'].update(gamma_earth=1.4, gamma_q=1.4, gamma_g=1.4)          # γf = 1,4 do livro
    for pos, v in dict(stem_soil=dict(diameter=16., spacing=.125), distribution=dict(diameter=8., spacing=.15),
                       base_top=dict(diameter=12.5, spacing=.10), base_bottom=dict(diameter=16., spacing=.15)).items():
        s['reinforcement'][pos].update(v)
    s['reinforcement']['key'] = dict(diameter=10., spacing=.15)     # armadura do dente: o livro não dá; sem ela, a prancha fica com pendência (não entra nos oráculos)
    s['armadura_auto'] = {k: False for k in s['armadura_auto']}               # armadura do livro, informada
    return s


def exemplo(chave: str) -> dict:
    """Projeto (não validado) do exemplo `chave` ('lint', 'lext' ou 'cortina')."""
    if chave == 'lint':
        return _projeto('Exemplo de validação — muro em L (Domingues, 1997, item 4.1)', _domingues(), 10.)
    if chave == 'lext':
        s = _domingues()
        S.trocar_tipologia(s, 'L-EXT')
        return _projeto('Exemplo — muro em L de divisa (adaptado de Domingues, 1997)', s, 10.)
    if chave == 'cortina':
        s = P.new_segment('T1', wall_height=6.)
        s['typology'] = 'CORTINA'
        s['soil'].update(gamma=17., phi=30., q=0., delta=0., beta=0., c=0.)
        s['criteria']['method'] = 'Rankine'
        s['criteria']['cortina'].update(sobreescavacao=False, mefp=False, delta_passivo='rankine', coesao_ativo=False,
                                        origem_Mk_Vk='A', metodo_ficha='completo', seguranca='gamma_ficha',
                                        gamma_ficha=1.4)
        s['cortina'].update(tipo='JUSTAPOSTA', D=.60, s=.60, H=6.)
        return _projeto('Exemplo de validação — cortina (Murthy, 2003, Example 20.1)', s, 6.)
    raise ValueError(f'exemplo desconhecido: {chave}')


# fonte e resultado de referência (o que o teste de validação confere), para a nota da tela
NOTAS = {
    'lint': ("Fonte: Domingues, P. C. (1997), dissertação EESC-USP, cap. 4, item 4.1. Referência: momento de "
             "tombamento ≈ 104 kN·m/m; no pé do fuste Mk = 88,99 e Md = 124,6 kN·m/m, Vd = 84 kN/m. O deslizamento não "
             "atende no app (dente sem passivo, ativo até o fundo do dente), mais conservador que o livro (D-38)."),
    'lext': ("Sem caso publicado validado para a divisa: é o muro de Domingues (1997, item 4.1) levado a L-EXT, com a "
             "base toda do lado livre. Use para conferir o fluxo; não há resultado de referência de livro."),
    'cortina': ("Fonte: Murthy, V. N. S. (2003), Geotechnical Engineering, cap. 20, Example 20.1 (areia seca, H = 6 m, "
                "γ = 17, φ' = 30°). Referência: Ka = 1/3, Kp = 3; ficha sem fator 6,05 m, de projeto (× 1,4) 8,47 m; "
                "Mmáx ≈ 460 kN·m por metro. Hipóteses da fonte fixadas nos Critérios do trecho (D-137)."),
}


def projeto_exemplo(chave: str) -> dict:
    """O exemplo validado (`project.validate`), pronto para trocar o projeto."""
    return P.validate(copy.deepcopy(exemplo(chave)))
