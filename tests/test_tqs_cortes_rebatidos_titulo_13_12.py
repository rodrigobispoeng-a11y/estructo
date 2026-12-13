"""13/12/2026 (Eng. Rodrigo: «ao importar uma obra do TQS, aparece um erro dizendo que o corte não tem nome definido
no pavimento», que bloqueava o processamento). Os cortes rebatidos lidos da prancha de fôrmas do TQS
(`tqs.cortes_rebatidos_dxf`, 10/12/2026) entravam com título vazio, e a validação do modelo acusa «<planta>: corte sem
título.» como ERRO. Agora cada corte rebatido sem título recebe R1, R2, … (o corte «local» não desenha título; as letras
A, B, … ficam para os cortes do edifício, os automáticos da emissão continuam A-A) e a obra já salva com o defeito
abre corrigida. Oráculo: a regra acima, contada à mão.
"""
from estructo.modelo import (CortePlanta, Edificio, Obra, Pavimento, Projeto, nomear_cortes_sem_titulo,
                             proxima_letra_corte, validar)
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from estructo.tqs import cortes_rebatidos_dxf as crd
from estructo.tqs.edificio_pasta import importar, ler_pasta

from test_tqs_edificio_pasta import pasta  # noqa: F401  (fixture: Fundacao 0 e Cobertura 3 m, VT1 e VT2 na Cobertura)


def _erros_de_corte(edificio):
    return [x for x in validar(Projeto(obra=Obra("x"), edificios=[edificio]))
            if x.severidade == "erro" and "corte" in x.mensagem.lower()]


def test_proxima_letra():
    assert proxima_letra_corte(set()) == "A"
    assert proxima_letra_corte({"A", "B"}) == "C"
    assert proxima_letra_corte({chr(ord("A") + i) for i in range(26)}) == "AA"


def test_importacao_com_cortes_rebatidos_nao_bloqueia(pasta, monkeypatch):  # noqa: F811
    """Obra importada pela pasta do TQS com dois cortes rebatidos na prancha de fôrmas da Cobertura: o encaixe na
    geometria tem teste próprio (test_forma_cobertura_pedidos_10_12); aqui, o que ele devolve (título vazio)."""
    (pasta / "Cobertura" / "021-FORMAS.DXF").write_text("")
    chamadas = []

    def falso(arq, edificio, pav_id):
        chamadas.append(arq.name)
        return [CortePlanta("", (0.0, 1.0), (2.0, 1.0), "local"), CortePlanta("", (1.0, 0.0), (1.0, 2.0), "local")], []
    monkeypatch.setattr(crd, "cortes_do_dxf", falso)
    monkeypatch.setattr("estructo.corte_rebatido.retas_fora_dos_pilares", lambda e, pid, cortes: cortes)
    e, avisos = importar(ler_pasta(pasta), 30.0)
    assert chamadas == ["021-FORMAS.DXF"]
    cob = next(p for p in e.pavimentos if p.nome == "Cobertura")
    assert [c.titulo for c in cob.cortes] == ["R1", "R2"]
    assert _erros_de_corte(e) == []


def test_obra_salva_sem_titulo_abre_corrigida():
    e = Edificio("Ed")
    e.cortes = [CortePlanta("A", (0.0, -1.0), (0.0, 5.0), "edificio", 2.0)]
    pav = Pavimento("Térreo", 0.0, 0.0)
    pav.cortes = [CortePlanta("", (0.0, 1.0), (2.0, 1.0), "local"), CortePlanta("R1", (0.0, 2.0), (2.0, 2.0), "local"),
                  CortePlanta("", (0.0, 3.0), (2.0, 3.0), "local"), CortePlanta(" ", (0.0, 4.0), (2.0, 4.0), "completo")]
    e.pavimentos = [pav]
    assert any("corte sem título" in x.mensagem for x in _erros_de_corte(e))
    projeto = de_dicionario(para_dicionario(Projeto(obra=Obra("x"), edificios=[e])))
    titulos = [c.titulo for c in projeto.edificios[0].pavimentos[0].cortes]
    # R1 já existe: os locais vazios ficam R2 e R3; o «completo» vazio desenha o título e leva a letra livre (B)
    assert titulos == ["R2", "R1", "R3", "B"]
    assert _erros_de_corte(projeto.edificios[0]) == []
    assert nomear_cortes_sem_titulo(projeto.edificios[0]) == 0
