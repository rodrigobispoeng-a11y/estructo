"""PS.5e: emissão da piscina. Os três detalhes do «Detalhar elementos» (paredes, positiva e negativa do fundo) vão para
as folhas como os outros: o das paredes numa folha «Armação de fundações» (pasta Contenções) e as plantas do fundo
numa «Armação de lajes»; a relação do aço de cada folha traz as posições do detalhe. Oráculo: a soma das relações das
duas folhas é a armação da piscina (`piscinas.armacao`), N por N."""
import sys

sys.path.insert(0, "tests")
from test_piscina_ps3_modelo import _edificio

from estructo.aplicacoes import detalhar as dtl
from estructo.desenho import folha as fl
from estructo.desenho import montagem as mt
from estructo.desenho import relacao_prancha as rp
from estructo.modelo import Obra, Projeto
from estructo.modelo import comandos as cm
from estructo.piscinas import armacao as ar
from estructo.piscinas import processamento as pp


def test_detalhes_da_piscina_nas_folhas_e_na_relacao_do_aco():
    e, pav, pis = _edificio()
    p = Projeto(obra=Obra("X", autores=["A"]), edificios=[e])
    cm.aplicar(e, dtl.detalhar(p, e, tipos=("piscinas",)).diferenca)
    docs = {d.nome: d for d in e.documentos}
    # PS.5i: e a planta de fôrmas cotada (28/11/2026 17h18), que não tem posições de aço
    assert set(docs) == {"PIS1", "PIS1 LF1 - Armadura positiva", "PIS1 LF1 - Armadura negativa", "PIS1 - Fôrma"}
    assert fl.folha_nova_para(e, docs["PIS1 - Fôrma"].id) is not None
    del docs["PIS1 - Fôrma"]
    folhas = {}
    for nome in ("PIS1", "PIS1 LF1 - Armadura positiva"):
        nova = fl.folha_nova_para(e, docs[nome].id)
        e.folhas.append(nova)
        folhas[nova.conteudo] = nova
    assert set(folhas) == {"Armação de fundações", "Armação de lajes"}
    for conteudo, ids in (("Armação de fundações", [docs["PIS1"].id]),
                          ("Armação de lajes", [docs[n].id for n in docs if n != "PIS1"])):
        r = mt.montar(e, [folhas[conteudo].id], documento_ids=ids)
        assert not r.nao_couberam
        cm.aplicar(e, r.diferenca)
    total: dict[int, int] = {}
    for folha in folhas.values():
        for bloco in rp.relacao(e, folha.id):
            for linha in bloco.linhas:
                total[linha.pos] = total.get(linha.pos, 0) + linha.quantidade
        assert rp.resumo(e, folha.id) is not None
    arm = ar.armar(pp.calcular(p, e, pav, pis))
    assert total == {int(q.nome[1:]): q.quantidade for q in arm.posicoes}
