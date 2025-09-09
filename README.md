# 🛒 Shopify Image Uploader

Script Python para fazer upload automatizado de imagens de produtos no Shopify a partir de uma planilha Excel com URLs.

## 📋 Funcionalidades

- ✅ **Upload em lote** de imagens por SKU
- ✅ **Validação automática** de URLs antes do upload
- ✅ **Substituição inteligente** de imagens existentes
- ✅ **Rate limiting seguro** para respeitar limites da API
- ✅ **Modo de teste (dry-run)** obrigatório
- ✅ **Cache de produtos** para performance
- ✅ **Retry automático** em caso de falhas
- ✅ **Logs detalhados** do processo

## 🚀 Instalação

### 1. Clone o repositório
```bash
git clone https://github.com/seu-usuario/shopify-image-uploader.git
cd shopify-image-uploader
```

### 2. Instale as dependências
```bash
pip install -r requirements.txt
```

### 3. Configure o projeto
```bash
# Copie o arquivo de configuração modelo
cp config.example.json config.json

# Edite com seus dados
nano config.json  # ou seu editor preferido
```

## ⚙️ Configuração

### 1. Obter credenciais do Shopify

1. **Acesse o painel admin** da sua loja Shopify
2. **Apps → Develop apps → Create an app**
3. **Configure as permissões necessárias:**
   - `read_products` - Para ler produtos existentes
   - `write_products` - Para fazer upload de imagens
4. **Gere o Access Token** e copie para o config.json

### 2. Configurar o arquivo config.json

```json
{
  "shopify": {
    "shop_url": "sua-loja.myshopify.com",
    "access_token": "seu-token-aqui"
  },
  "files": {
    "spreadsheet_path": "sua-planilha.xlsx"
  },
  "processing": {
    "replace_existing": true,
    "keep_first_image": false,
    "validate_urls": true
  }
}
```

### 3. Preparar a planilha

Estrutura esperada da planilha Excel:

| SKU | URL Imagem 1 | URL Imagem 2 | URL Imagem 3 |
|-----|-------------|-------------|-------------|
| PROD001 | https://exemplo.com/img1.jpg | https://exemplo.com/img2.jpg | https://exemplo.com/img3.jpg |
| PROD002 | https://exemplo.com/img4.jpg | | |

**Notas importantes:**
- A coluna **SKU** é obrigatória
- Colunas de imagem são **detectadas automaticamente** (palavras-chave: url, imagem, image, foto, photo)
- URLs vazias são ignoradas
- Suporta até 10 imagens por produto

## 🏃‍♂️ Como usar

### 1. Teste primeiro (obrigatório)
```bash
python shopify_images_uploader.py
```

O script **sempre executa um dry-run primeiro** para mostrar o que será feito:

```
🧪 EXECUTANDO TESTE (DRY RUN)
📦 [1/100] Processando SKU: PROD001
  📸 URLs válidas encontradas: 3
  🧪 [DRY RUN] Simularia upload de 3 imagens

📊 RESULTADOS DO TESTE:
✅ Que seriam processados: 95
🔍 Não encontrados: 5
🖼️ Imagens válidas: 287
⚠️ Imagens inválidas: 13
```

### 2. Execute o upload real
Após revisar os resultados do teste, confirme para executar:
```
Deseja executar o upload real? (sim/nao): sim
```

## 🔧 Configurações Importantes

### Rate Limiting
```json
"rate_limiting": {
  "request_delay": 2.0,     // Pausa entre requisições (segundos)
  "batch_delay": 30.0,      // Pausa entre lotes (segundos)
  "batch_size": 3           // Produtos por lote
}
```

### Modo de Substituição
```json
"processing": {
  "replace_existing": true,   // Substituir imagens existentes?
  "keep_first_image": false   // Manter primeira imagem ao substituir?
}
```

**Cenários:**
- `replace_existing: false` → **Adiciona** novas imagens às existentes
- `replace_existing: true, keep_first_image: false` → **Substitui todas** as imagens
- `replace_existing: true, keep_first_image: true` → **Mantém a primeira**, substitui o resto

### Retomar Upload
Se o processo for interrompido, você pode retomar de onde parou:
```json
"processing": {
  "start_from": 50  // Começar da linha 50
}
```

## 📊 Monitoramento

### Logs em tempo real
```
📦 [1/100] Processando SKU: PROD001
  📸 URLs válidas encontradas: 3
  ✅ Imagem 1 enviada com sucesso
  ✅ Imagem 2 enviada com sucesso
  ❌ Erro ao enviar imagem 3
⏳ Pausa entre lotes 30.0s........ ✓
```

### Estatísticas finais
```
============================================================
🏆 RESULTADOS FINAIS:
============================================================
📋 Total produtos: 100
✅ Sucessos: 95
❌ Erros: 2
🔍 Não encontrados: 3
🖼️ Imagens válidas: 287
⚠️ Imagens inválidas: 13
📦 Lotes processados: 32

🎉 UPLOAD CONCLUÍDO!
```

## ⚠️ Problemas Comuns

### URLs inválidas
- **Causa:** URLs que não respondem ou estão quebradas
- **Solução:** Ative `validate_urls: true` para detectar antes do upload

### Produto não encontrado
- **Causa:** SKU não existe na loja ou está inativo
- **Solução:** Verifique se o SKU está correto no Shopify

### Rate limit atingido
- **Causa:** Muitas requisições muito rápidas
- **Solução:** Aumente os valores em `rate_limiting`

### Falha de conexão
- **Causa:** Problemas de rede ou timeout
- **Solução:** O script tenta automaticamente 3 vezes

## 🛠️ Troubleshooting

### Retomar upload interrompido
```json
"processing": {
  "start_from": 50  // Linha onde parou
}
```

### Ajustar velocidade
```json
"rate_limiting": {
  "request_delay": 3.0,    // Mais lento
  "batch_delay": 60.0,     // Pausas maiores
  "batch_size": 2          // Lotes menores
}
```

### Debug de URLs
```json
"processing": {
  "validate_urls": true    // Sempre recomendado
}
```

## 📝 Licença

Este projeto é de uso livre. Sinta-se à vontade para contribuir!

## 🤝 Contribuição

1. Fork o projeto
2. Crie uma branch (`git checkout -b feature/nova-funcionalidade`)
3. Commit suas mudanças (`git commit -m 'feat: adiciona nova funcionalidade'`)
4. Push para a branch (`git push origin feature/nova-funcionalidade`)
5. Abra um Pull Request

## 📞 Suporte

Se encontrar problemas:
1. Verifique se seguiu todos os passos de configuração
2. Consulte a seção **Problemas Comuns**
3. Abra uma **Issue** no GitHub com:
   - Descrição do problema
   - Logs de erro
   - Configuração (sem dados sensíveis)

---

**⚡ Dica:** Sempre teste com poucos produtos primeiro ajustando `start_from` e usando um arquivo menor!