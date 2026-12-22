"""10/12/2026 (OBRA-7, 03-TOPO-FUND2 «Armadura positiva»): um objeto posto duas vezes no mesmo documento (mesmo id)
fazia a validação recusar o comando inteiro do detalhamento («identificador de objeto repetido»), e nenhum detalhe do
edifício entrava no projeto. Agora a cópia ganha outro id, o desenho não muda e os outros detalhes entram."""
from estructo.aplicacoes import detalhar as dt
from estructo.desenho import documento as dd
from estructo.modelo import comandos as cmd

from test_fatia_laje import caso


def test_objeto_repetido_ganha_outro_id_e_o_detalhamento_entra():
    proj, ed, _ter, _laje = caso(carga=2.0)
    docs, avisos = dt.gerar(proj, ed, ("lajes",))
    pos = next(d for d in docs if d.nome.endswith("positiva"))
    n = len(pos.objetos)
    repetido = pos.objetos[0]
    pos.objetos.append(repetido)                     # a mesma peça duas vezes, como no 03-TOPO-FUND2
    assert "identificador de objeto repetido" in dd.validar(pos)
    res = dt.detalhar(proj, ed, ("lajes",), docs=docs, avisos=avisos)
    assert any("objeto repetido" in a for a in res.avisos)
    assert len(pos.objetos) == n + 1 and len({o.id for o in pos.objetos}) == n + 1
    assert pos.objetos[-1].primitiva == repetido.primitiva and pos.objetos[-1].id != repetido.id
    assert dd.validar(pos) == []
    cmd.Historico(proj).executar(res.diferenca)    # o comando inteiro entra
    assert sorted(d.nome for d in ed.documentos if d.tipo == "armadura_laje") == [
        "Térreo - Armadura negativa", "Térreo - Armadura positiva"]
