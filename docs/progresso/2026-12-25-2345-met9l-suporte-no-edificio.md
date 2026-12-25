## 25/12/2026 — MET.9l Suporte das terças no edifício metálico

- Cada suporte de terça U ou Ue dobrada é verificado com os esforços do pórtico, as correntes presas nele e a carga variável em vãos alternados.
- A espessura da chapa sai sozinha, uma por macro, ou pelo critério «Metálicas: chapa do suporte das terças de perfil dobrado».
- O relatório «Perfis de aço», a página da terça e a Central mostram o suporte. O aproveitamento da terça não muda.
- Testes: `tests/test_suporte_no_edificio_met9l.py`, com a estática à mão e a soma dos suportes igual à carga do telhado.
- Corrigido: a macro de terças com apoio «Contínuas» sobre tesouras deixava as pontas engastadas, e o pórtico não resolvia. Agora as pontas são
  articuladas, como nos outros dois apoios.
- Hipóteses: D-3324. Tela aprovada pelo Eng. Rodrigo em 25/12/2026. Pendências: lançamento, 3D, peso e detalhe na MET.9m.
