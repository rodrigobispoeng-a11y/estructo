"""JA.28 (20/12/2026): a Central de critérios com muitas sobrescritas (obra importada) não faz contas quadráticas na
abertura. O filtro «Alterados do padrão» e as chaves alteradas saem iguais aos da conta antiga (oráculo: a conta
direta, chave a chave, escrita aqui), e a lista de critérios é montada uma vez só por atualização."""
from estructo import criterios as cr
from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto
from estructo_ui.janelas import criterios as jc
from estructo_ui.janelas.criterios import ALTERADOS, JanelaCriterios


def _projeto():
    pavs = [Pavimento(f"P{i}", 3.0 * i, 3.0) for i in range(3)]
    e = Edificio("Torre A", pavimentos=pavs)
    criterios = [Criterio("gama_c", 1.5, "escritório"), Criterio("gama_s", 1.2, "edifício", e.id),
                 Criterio("gama_s", 1.1, "escritório"), Criterio("gama_f", 1.3, "elemento", "V1"),   # oculto
                 Criterio("zzz", 1.0, "escritório")]                                              # desconhecido
    criterios += [Criterio("flecha_denominador", 300.0 + 10 * i, "pavimento", p.id) for i, p in enumerate(pavs)]
    return Projeto(obra=Obra("X", autores=["Eng. Rodrigo"]), edificios=[e], criterios=criterios)


def _alteradas_direto(j, novos):
    """A conta de antes do JA.28: para cada chave, as assinaturas das duas listas inteiras."""
    def assinatura(lista):
        return sorted((c.chave, c.escopo, c.alvo, repr(c.valor)) for c in lista)
    chaves = {c.chave for c in novos} | {c.chave for c in j.projeto.criterios}
    return {k for k in chaves if assinatura([c for c in novos if c.chave == k])
            != assinatura([c for c in j.projeto.criterios if c.chave == k])}


def test_filtro_alterados_igual_a_conta_direta(qtbot):
    j = JanelaCriterios(_projeto(), so_alterados=True)
    qtbot.addWidget(j)
    assert j.filtro.currentData() == ALTERADOS
    com_sobrescrita = {c.chave for c in j.criterios()}
    assert j.visiveis() == [d.chave for d in cr.CATALOGO if d.chave in com_sobrescrita]
    assert "gama_f" in j.visiveis()          # sobrescrita por elemento (fora da tela) conta como alterado


def test_chaves_alteradas_iguais_a_conta_direta(qtbot):
    j = JanelaCriterios(_projeto())
    qtbot.addWidget(j)
    assert j.chaves_alteradas() == set() == _alteradas_direto(j, j.criterios())
    j.definir_valor_projeto("gama_c", None)              # apaga uma
    j.definir_valor_projeto("gama_s", 1.25)              # muda outra
    j.definir_valor_projeto("flecha_denominador", 400.0) # cria a de escritório
    novos = j.criterios()
    assert j.chaves_alteradas() == j.chaves_alteradas(novos) == _alteradas_direto(j, novos) \
        == {"gama_c", "gama_s", "flecha_denominador"}


def test_ids_preservados_e_novos_unicos(qtbot):
    projeto = _projeto()
    j = JanelaCriterios(projeto)
    qtbot.addWidget(j)
    j.definir_valor_projeto("gama_c", 1.45)              # muda uma existente
    ids_originais = {c.id for c in projeto.criterios}
    novos = j.criterios()
    mantidos = [c for c in novos if c.id in ids_originais]
    assert len(mantidos) == len(projeto.criterios)
    assert len({c.id for c in novos}) == len(novos)


def test_uma_lista_de_criterios_por_atualizacao(qtbot, monkeypatch):
    chamadas = []
    original = jc.JanelaCriterios.criterios

    def criterios(self):
        chamadas.append(1)
        return original(self)
    monkeypatch.setattr(jc.JanelaCriterios, "criterios", criterios)
    j = JanelaCriterios(_projeto(), so_alterados=True)
    qtbot.addWidget(j)
    assert len(chamadas) == 1                # antes: 3 (atualizar, chaves alteradas, filtro)
