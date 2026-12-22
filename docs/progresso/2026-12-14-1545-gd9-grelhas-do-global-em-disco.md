## 14/12/2026 — GD.9: grelhas do último global em disco para o «Gerar detalhamento» do projeto reaberto

Achado da frente da emissão: com o projeto aberto de novo (sem o global na sessão), o «Gerar detalhamento» resolvia
outra vez a grelha e o pórtico das mesas de cada pavimento nos textos das lajes, e cada viga protendida o pórtico
inteiro na etapa Protensão (`da_viga` → `refazer_pelo_calculo` → `portico_resolvido`, uma vez por viga). OBRA-7 passava
de 80 min; OBRA-3: cabos 412 s, textos 443 s com os cabos.

- `analitico.memoria_grelhas`: ao fim do global, as grelhas dele (`ResultadoGlobal.vigas`, já com as vigas) vão
  para a memória do G3 numa pasta irmã (`memoria-grelhas`, 2 GB), com a chave das assinaturas do modelo (D-16) e
  a impressão do código. Os textos das lajes usam as do modelo igual ao de agora (`do_modelo`). A Protensão usa
  as do último global deste edifício, como na sessão, e a RPU mudada depois dele é avisada pelas assinaturas dele
  (`do_ultimo_global`, D-1990).
- `memoria_lances.ler_em/gravar_em`: a mesma leitura e gravação em outra pasta. A chave das grelhas sai do JSON das
  entradas, porque o pickle das mesmas entradas mudava com a identidade dos objetos.
- OBRA-3 aberta de novo: cabos 412 → 5 s, textos 443 → 16 s (os mesmos da sessão do global). DXF e PDF das 37 folhas
  iguais aos da sessão do global e aos do caminho antigo (só a perspectiva difere, como entre duas rodadas).
- Teste `test_gd9_memoria_grelhas.py`.
- Fica de fora: um 2º «Gerar detalhamento» depois de salvar e reabrir. Os cabos gerados mudam as assinaturas, então
  os textos voltam a resolver as grelhas; os cabos continuam pelo último global.
