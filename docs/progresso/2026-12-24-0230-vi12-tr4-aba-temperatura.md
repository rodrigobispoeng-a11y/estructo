## 24/12/2026 — VI.12 TR.4: aba «Temperatura» nos Dados do edifício

- Tabela por pavimento: temperatura 1 e 2 (uniforme e entre faces) e retração equivalente, em °C. Vazio = sem a ação.
- Usa as mesmas linhas da aba Pavimentos (pavimento novo ou removido acompanha) e o comando `SubstituirEdificio`, com desfazer.
- Valor inválido trava o OK e diz a aba. Testes em `tests/test_janela_temperatura_tr4.py`.
- **Pendência:** ok visual do Eng. Rodrigo.
