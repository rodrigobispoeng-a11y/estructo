# Matriz normativa (camada C1)

Plano de validação independente, camada C1 (`../PLANO-VALIDACAO-INDEPENDENTE.md`). Uma ficha por dispositivo
normativo usado no código, num arquivo por norma: `NBR-6118.md`, `NBR-6122.md`, `NBR-8681.md`, `NBR-11682.md` etc.
O relatório de cobertura (`python -m tools.validacao.cobertura_normativa`, saída em
`../relatorios/cobertura-normativa.md`) cruza as fichas com as citações do código e com os testes de fronteira.

As fichas começam no VI.2 (pilares). Esta pasta só traz o formato.

## Formato da ficha

O título de nível 2 começa pelo número do item (ou «Tabela n.n»), exatamente como o código o cita. O resto do título é
livre. A ficha cita o item e escreve a fórmula com as nossas palavras; **nunca** reproduz o texto da norma (CLAUDE.md).

```markdown
## 11.3.3.4.3 — Momento mínimo de 1ª ordem

- Edição: NBR 6118:2023 com a Emenda 1:2026 (igual na 2014).
- Fórmula: M1d,mín = Nd · (0,015 + 0,03·h), com h em metros.
- Código: `estructo/pilares/...` (função ...).
- Limites testados: h abaixo, no e acima de ...; Nd = 0.
- Testes: `tests/test_....py::test_...` (fronteira), `tests/test_....py::test_...`.
- Fontes de outra natureza (princípio 1): C3 Araújo, v. 3, 4ª ed., p. ...
```

## Marcador nos testes

O teste que confere o item leva o marcador `norma`. `fronteira=True` quando o teste confere os dois lados e o próprio
limite (um pouco abaixo, exatamente no limite e um pouco acima):

```python
@pytest.mark.norma("NBR 6118", "11.3.3.4.3", fronteira=True)
def test_m1d_min_na_fronteira():
    ...
```

Também vale no arquivo inteiro: `pytestmark = pytest.mark.norma("NBR 6118", "17.3.5.2")`.
