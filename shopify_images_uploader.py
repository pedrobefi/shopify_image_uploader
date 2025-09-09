import requests
import json
import pandas as pd
import time
import random
from typing import Dict, List, Optional
import urllib.parse
import os
from pathlib import Path

def carregar_configuracao():
    """
    Carrega as configurações do arquivo config.json
    """
    config_path = Path('config.json')
    
    if not config_path.exists():
        print("❌ Erro: Arquivo config.json não encontrado!")
        print("💡 Copie o arquivo config.example.json para config.json e configure seus parâmetros")
        return None
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        # Validar campos obrigatórios
        required_fields = ['shopify.shop_url', 'shopify.access_token']
        for field in required_fields:
            keys = field.split('.')
            value = config
            for key in keys:
                if key not in value:
                    print(f"❌ Erro: Campo obrigatório '{field}' não encontrado no config.json")
                    return None
                value = value[key]
        
        return config
    except json.JSONDecodeError as e:
        print(f"❌ Erro ao ler config.json: {e}")
        return None
    except Exception as e:
        print(f"❌ Erro inesperado ao carregar configuração: {e}")
        return None

class ShopifyImageUploader:
    def __init__(self, shop_url: str, access_token: str, config: dict):
        """
        Inicializa o uploader com as credenciais da Shopify
        
        Args:
            shop_url: URL da sua loja (ex: "minhaloja.myshopify.com")
            access_token: Token de acesso da API Admin
            config: Configurações do sistema
        """
        self.shop_url = shop_url.replace('https://', '').replace('http://', '')
        self.access_token = access_token
        self.config = config
        self.base_url = f"https://{self.shop_url}/admin/api/{config['shopify']['api_version']}"
        self.headers = {
            'X-Shopify-Access-Token': access_token,
            'Content-Type': 'application/json'
        }
        
        # Rate limiting - carregado da configuração
        rate_limits = config['rate_limiting']
        self.request_delay = rate_limits['request_delay']
        self.batch_delay = rate_limits['batch_delay']
        self.batch_size = rate_limits['batch_size']
        
        # Cache de produtos
        self.products_cache = {}
        self.cache_loaded = False
        
    def wait_with_progress(self, seconds: float, message: str = "Aguardando"):
        """
        Espera com indicador de progresso
        """
        print(f"⏳ {message} {seconds:.1f}s", end="")
        for i in range(int(seconds)):
            time.sleep(1)
            print(".", end="", flush=True)
        time.sleep(seconds % 1)
        print(" ✓")
        
    def make_request(self, method: str, endpoint: str, data: dict = None, max_retries: int = 3) -> Optional[dict]:
        """
        Faz uma requisição para a API com retry automático
        """
        url = f"{self.base_url}{endpoint}"
        
        for attempt in range(max_retries):
            try:
                if method.upper() == 'GET':
                    response = requests.get(url, headers=self.headers, timeout=30)
                elif method.upper() == 'POST':
                    response = requests.post(url, headers=self.headers, json=data, timeout=30)
                elif method.upper() == 'PUT':
                    response = requests.put(url, headers=self.headers, json=data, timeout=30)
                else:
                    raise ValueError(f"Método HTTP não suportado: {method}")
                
                if response.status_code == 429:  # Rate limit exceeded
                    retry_after = int(response.headers.get('Retry-After', 60))
                    print(f"\n⚠️ Rate limit atingido. Aguardando {retry_after}s...")
                    time.sleep(retry_after)
                    continue
                
                if response.status_code in [200, 201]:
                    return response.json()
                else:
                    print(f"❌ Erro HTTP {response.status_code}: {response.text}")
                    if attempt < max_retries - 1:
                        wait_time = (attempt + 1) * 5
                        print(f"🔄 Tentativa {attempt + 2}/{max_retries} em {wait_time}s...")
                        time.sleep(wait_time)
                    
            except requests.exceptions.RequestException as e:
                print(f"❌ Erro de conexão: {e}")
                if attempt < max_retries - 1:
                    wait_time = (attempt + 1) * 5
                    print(f"🔄 Tentativa {attempt + 2}/{max_retries} em {wait_time}s...")
                    time.sleep(wait_time)
        
        return None
    
    def load_products_cache(self):
        """
        Carrega todos os produtos em cache para busca rápida por SKU
        """
        if self.cache_loaded:
            return
            
        print("📦 Carregando cache de produtos...")
        
        all_products = []
        page_info = None
        page = 1
        
        while True:
            endpoint = "/products.json?limit=250"
            if page_info:
                endpoint += f"&page_info={page_info}"
                
            response = self.make_request('GET', endpoint)
            if not response:
                break
                
            products = response.get('products', [])
            if not products:
                break
                
            all_products.extend(products)
            print(f"  📄 Página {page}: {len(products)} produtos")
            
            # Verificar se há próxima página
            link_header = response.get('link', '')
            if 'rel="next"' not in link_header:
                break
                
            # Extrair page_info do link header (simplificado)
            page += 1
            time.sleep(self.request_delay)
        
        # Criar cache por SKU
        for product in all_products:
            sku = product.get('handle', '')
            if not sku:
                # Fallback para variants se não tiver handle
                for variant in product.get('variants', []):
                    variant_sku = variant.get('sku', '')
                    if variant_sku:
                        self.products_cache[variant_sku] = product
                        break
            else:
                self.products_cache[sku] = product
        
        print(f"✅ Cache carregado: {len(self.products_cache)} produtos")
        self.cache_loaded = True
    
    def find_product_by_sku(self, sku: str) -> Optional[dict]:
        """
        Busca um produto pelo SKU
        """
        if not self.cache_loaded:
            self.load_products_cache()
        
        return self.products_cache.get(sku)
    
    def validate_image_url(self, url: str) -> bool:
        """
        Valida se a URL da imagem é acessível
        """
        if not url or not isinstance(url, str):
            return False
            
        if not url.startswith(('http://', 'https://')):
            return False
        
        try:
            response = requests.head(url, timeout=10, allow_redirects=True)
            return response.status_code == 200
        except:
            return False
    
    def upload_product_images(self, product_id: str, image_urls: List[str], 
                            replace_existing: bool = False, keep_first_image: bool = True) -> dict:
        """
        Faz upload das imagens para um produto
        """
        result = {
            'success': False,
            'uploaded_count': 0,
            'skipped_count': 0,
            'error_count': 0,
            'errors': []
        }
        
        try:
            # Se replace_existing = True, remover imagens existentes (exceto a primeira se keep_first_image = True)
            if replace_existing:
                existing_images = self.make_request('GET', f"/products/{product_id}/images.json")
                if existing_images and existing_images.get('images'):
                    images_to_delete = existing_images['images']
                    
                    if keep_first_image and len(images_to_delete) > 0:
                        images_to_delete = images_to_delete[1:]  # Manter primeira imagem
                    
                    for img in images_to_delete:
                        delete_response = self.make_request('DELETE', f"/products/{product_id}/images/{img['id']}.json")
                        if delete_response:
                            print(f"  🗑️ Imagem removida: {img['id']}")
                        time.sleep(self.request_delay)
            
            # Fazer upload das novas imagens
            for i, url in enumerate(image_urls):
                if not self.validate_image_url(url):
                    print(f"  ⚠️ URL inválida (posição {i+1}): {url}")
                    result['error_count'] += 1
                    result['errors'].append(f"URL inválida: {url}")
                    continue
                
                image_data = {
                    "image": {
                        "src": url,
                        "position": i + 1
                    }
                }
                
                response = self.make_request('POST', f"/products/{product_id}/images.json", image_data)
                
                if response:
                    print(f"  ✅ Imagem {i+1} enviada com sucesso")
                    result['uploaded_count'] += 1
                else:
                    print(f"  ❌ Erro ao enviar imagem {i+1}")
                    result['error_count'] += 1
                    result['errors'].append(f"Erro no upload da imagem {i+1}")
                
                time.sleep(self.request_delay)
            
            result['success'] = result['uploaded_count'] > 0
            
        except Exception as e:
            result['errors'].append(str(e))
            print(f"❌ Erro geral no upload: {e}")
        
        return result
    
    def process_images_spreadsheet(self, file_path: str, dry_run: bool = True, start_from: int = 0) -> dict:
        """
        Processa planilha com SKUs e URLs de imagens
        """
        processing_config = self.config['processing']
        
        # Ler planilha
        print(f"📊 Lendo planilha: {file_path}")
        df = pd.read_excel(file_path)
        
        # Detectar colunas de imagem automaticamente
        image_columns = []
        for col in df.columns:
            col_lower = col.lower()
            if any(keyword in col_lower for keyword in ['url', 'imagem', 'image', 'foto', 'photo']):
                image_columns.append(col)
        
        print(f"🖼️ Colunas de imagem detectadas: {image_columns}")
        
        # Estatísticas
        stats = {
            'total_linhas': len(df),
            'sucessos': 0,
            'erros': 0,
            'produtos_nao_encontrados': 0,
            'imagens_validas': 0,
            'imagens_invalidas': 0,
            'batches_processados': 0
        }
        
        processed = 0
        batch_count = 0
        
        for index, row in df.iterrows():
            if index < start_from:
                continue
                
            sku = str(row.get('SKU', '')).strip()
            if not sku:
                continue
            
            print(f"\n📦 [{index+1}/{len(df)}] Processando SKU: {sku}")
            
            # Buscar produto
            product = self.find_product_by_sku(sku)
            if not product:
                print(f"  ⚠️ Produto não encontrado: {sku}")
                stats['produtos_nao_encontrados'] += 1
                continue
            
            # Coletar URLs válidas
            image_urls = []
            for col in image_columns:
                url = row.get(col, '')
                if isinstance(url, str) and url.strip():
                    url = url.strip()
                    if processing_config['validate_urls']:
                        if self.validate_image_url(url):
                            image_urls.append(url)
                            stats['imagens_validas'] += 1
                        else:
                            print(f"  ⚠️ URL inválida em {col}: {url}")
                            stats['imagens_invalidas'] += 1
                    else:
                        image_urls.append(url)
                        stats['imagens_validas'] += 1
            
            if not image_urls:
                print(f"  ⚠️ Nenhuma URL válida encontrada para {sku}")
                continue
            
            print(f"  📸 URLs válidas encontradas: {len(image_urls)}")
            
            # Modo dry-run ou execução real
            if dry_run:
                print(f"  🧪 [DRY RUN] Simularia upload de {len(image_urls)} imagens")
                stats['sucessos'] += 1
            else:
                result = self.upload_product_images(
                    product['id'], 
                    image_urls,
                    replace_existing=processing_config['replace_existing'],
                    keep_first_image=processing_config['keep_first_image']
                )
                
                if result['success']:
                    stats['sucessos'] += 1
                else:
                    stats['erros'] += 1
            
            processed += 1
            
            # Pausa entre lotes
            if processed % self.batch_size == 0:
                batch_count += 1
                stats['batches_processados'] = batch_count
                
                if not dry_run and batch_count * self.batch_size < len(df):
                    self.wait_with_progress(self.batch_delay, f"Pausa entre lotes ({batch_count})")
        
        return stats

def main():
    """Função principal"""
    
    # Carregar configuração
    config = carregar_configuracao()
    if config is None:
        return
    
    # Inicializar uploader
    uploader = ShopifyImageUploader(
        shop_url=config['shopify']['shop_url'],
        access_token=config['shopify']['access_token'],
        config=config
    )
    
    # Obter arquivo da planilha
    file_path = config['files']['spreadsheet_path']
    
    if not os.path.exists(file_path):
        print(f"❌ Arquivo não encontrado: {file_path}")
        return
    
    # Configurações de processamento
    processing_config = config['processing']
    start_from = processing_config.get('start_from', 0)
    
    print(f"🚀 INICIANDO SHOPIFY IMAGE UPLOADER")
    print(f"📁 Planilha: {file_path}")
    print(f"🔄 Substituir existentes: {processing_config['replace_existing']}")
    print(f"🖼️ Manter primeira imagem: {processing_config['keep_first_image']}")
    print(f"⚡ Tamanho do lote: {uploader.batch_size}")
    
    # Primeiro: DRY RUN obrigatório
    print(f"\n{'='*60}")
    print("🧪 EXECUTANDO TESTE (DRY RUN)")
    print(f"{'='*60}")
    
    stats = uploader.process_images_spreadsheet(
        file_path=file_path,
        dry_run=True,
        start_from=start_from
    )
    
    print(f"\n{'='*50}")
    print("📊 RESULTADOS DO TESTE:")
    print(f"{'='*50}")
    print(f"📋 Total produtos: {stats['total_linhas']}")
    print(f"✅ Que seriam processados: {stats['sucessos']}")
    print(f"🔍 Não encontrados: {stats['produtos_nao_encontrados']}")
    print(f"🖼️ Imagens válidas: {stats['imagens_validas']}")
    print(f"⚠️ Imagens inválidas: {stats['imagens_invalidas']}")
    
    # Perguntar se quer executar de verdade
    print(f"\n⚠️ ATENÇÃO: Isso irá modificar sua loja Shopify!")
    resposta = input("Deseja executar o upload real? (sim/nao): ").lower()
    
    if resposta in ['sim', 's', 'yes', 'y']:
        print(f"\n🚀 INICIANDO UPLOAD COMPLETO...")
        print(f"⚠️ Isso pode levar MUITO tempo!")
        print(f"⏱️ Estimativa: ~{(stats['total_linhas'] * stats['imagens_validas'] * uploader.request_delay / 60):.1f} min")
        
        final_stats = uploader.process_images_spreadsheet(
            file_path=file_path,
            dry_run=False,
            start_from=start_from
        )
        
        print(f"\n{'=' * 60}")
        print("🏆 RESULTADOS FINAIS:")
        print(f"{'=' * 60}")
        print(f"📋 Total produtos: {final_stats['total_linhas']}")
        print(f"✅ Sucessos: {final_stats['sucessos']}")
        print(f"❌ Erros: {final_stats['erros']}")
        print(f"🔍 Não encontrados: {final_stats['produtos_nao_encontrados']}")
        print(f"🖼️ Imagens válidas: {final_stats['imagens_validas']}")
        print(f"⚠️ Imagens inválidas: {final_stats['imagens_invalidas']}")
        print(f"📦 Lotes processados: {final_stats['batches_processados']}")
        print(f"\n🎉 UPLOAD CONCLUÍDO!")
    else:
        print("❌ Cancelado pelo usuário.")

if __name__ == "__main__":
    main()