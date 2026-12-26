"""IU.F6 (04/12/2026, interface fluida): `revisoes.calcular_hash` sem converter a documentação, que sai do hash de
qualquer jeito. Oráculo: o hash calculado pelo caminho antigo, escrito aqui por extenso (conteúdo inteiro, cópia
profunda, `_sem_revisao` com cópia), é o mesmo; e o edifício não muda (a documentação continua lá)."""
from __future__ import annotations

import hashlib
import json

from estructo.modelo import revisoes as rv
from tests.test_folha_p7c import _montar


def _hash_antigo(projeto, edificio) -> str:
    texto = json.dumps(rv._sem_revisao(rv.conteudo(projeto, edificio)), sort_keys=True, ensure_ascii=False,
                       separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def test_mesmo_hash_sem_a_documentacao_e_sem_mexer_no_edificio():
    projeto, ed, _folha, _hist, _s1, _executar = _montar()
    assert ed.documentos and ed.folhas
    docs, folhas = list(ed.documentos), list(ed.folhas)
    assert rv.calcular_hash(projeto, ed) == _hash_antigo(projeto, ed)
    assert ed.documentos == docs and ed.folhas == folhas
    ed.pavimentos[0].nome += " (outro)"                     # o hash continua mudando com o modelo
    assert rv.calcular_hash(projeto, ed) == _hash_antigo(projeto, ed)
    ed.documentos.clear()                                   # e não muda com a documentação
    h = rv.calcular_hash(projeto, ed)
    ed.documentos.extend(docs)
    assert rv.calcular_hash(projeto, ed) == h
