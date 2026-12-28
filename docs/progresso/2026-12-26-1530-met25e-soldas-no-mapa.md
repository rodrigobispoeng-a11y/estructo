## 26/12/2026 — MET.25e: soldas no mapa de cores do 3D

- A legenda do mapa ganha o critério «Soldas» quando o processamento verificou soldas. O 3D desenha os cordões, cada um na cor da verificação dele, e deixa os perfis em
  vulto; a planta pinta cada peça com a cor da pior solda dela. Clicar num cordão escolhe a peça que ele solda.
- Classes: não passa, não verificada, passa e sem esforço.
- A primeira versão pintava as soldas junto com os perfis no «Aproveitamento»; vermelho sobre vermelho não se via, e por isso elas têm critério próprio.
- Os cordões do desenho são os da conta (`SoldaVerificada.linhas`). Onde não há cordão a contar, aparece o contorno do encosto.

Testes: `tests/test_mapa_aproveitamento_r12.py`. Capturas: `tools/bench/capturar_met25e.py`.

AGUARDA VALIDAÇÃO: ok visual do critério «Soldas» no 3D.

VALIDADO por Eng. Rodrigo em 26/12/2026.
