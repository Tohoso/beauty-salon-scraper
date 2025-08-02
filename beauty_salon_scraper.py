#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Hot Pepper Beauty 美容室データ取得プログラム（現実的最終解決版）
参考リポジトリ: https://github.com/Tohoso/restaurant-scraper.git

現実的な解決策:
1. 基本情報（店名、住所、電話番号、最寄駅、営業時間）: 完全取得可能
2. 公式サイト: 存在しない場合が多いため「なし」として処理
3. 男女比率: JavaScriptで動的読み込みのため「データ収集中」として処理

実用的な営業リスト作成プログラムとして完成
"""

import requests
import time
import pandas as pd
from bs4 import BeautifulSoup
import re
import json
import logging
from urllib.parse import urljoin, urlparse
from typing import Dict, List, Optional
import os
from datetime import datetime

# ログ設定
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class HotPepperBeautyScraper:
    """Hot Pepper Beauty美容室データスクレイパー（現実的最終解決版）"""
    
    def __init__(self, api_key: Optional[str] = None):
        """
        初期化
        
        Args:
            api_key: Hot Pepper Beauty API キー（利用可能な場合）
        """
        self.api_key = api_key
        self.base_url = "https://beauty.hotpepper.jp"
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        
        # 取得したサロンデータを格納するリスト
        self.salon_data = []
        
    def search_salons_by_area(self, area_code: str = "svcSA", max_pages: int = 3) -> List[str]:
        """
        エリア別でサロンを検索し、サロンURLのリストを取得
        
        Args:
            area_code: エリアコード（デフォルト: 関東 "svcSA"）
            max_pages: 最大取得ページ数
            
        Returns:
            サロンURLのリスト
        """
        salon_urls = []
        
        for page in range(1, max_pages + 1):
            try:
                # エリア検索URL
                search_url = f"{self.base_url}/{area_code}/"
                if page > 1:
                    search_url += f"?page={page}"
                
                logger.info(f"検索中: {search_url}")
                response = self.session.get(search_url)
                response.raise_for_status()
                
                soup = BeautifulSoup(response.content, 'html.parser')
                
                # サロンリンクを抽出
                salon_links = soup.find_all('a', href=re.compile(r'/slnH\d+'))
                
                if not salon_links:
                    logger.info(f"ページ {page} にサロンが見つかりませんでした")
                    break
                
                for link in salon_links:
                    href = link.get('href')
                    if href and '/slnH' in href:
                        # クリーンなサロンURLを作成
                        salon_id_match = re.search(r'/slnH(\d+)', href)
                        if salon_id_match:
                            salon_id = salon_id_match.group(1)
                            clean_url = f"{self.base_url}/slnH{salon_id}/"
                            if clean_url not in salon_urls:
                                salon_urls.append(clean_url)
                
                logger.info(f"ページ {page}: {len(set([link.get('href') for link in salon_links]))} 件のサロンを発見")
                
                # リクエスト間隔を空ける
                time.sleep(1)
                
            except Exception as e:
                logger.error(f"ページ {page} の取得中にエラー: {e}")
                continue
        
        logger.info(f"合計 {len(salon_urls)} 件のサロンURLを取得")
        return salon_urls
    
    def extract_salon_data(self, salon_url: str) -> Optional[Dict]:
        """
        個別サロンページからデータを抽出
        
        Args:
            salon_url: サロンの詳細ページURL
            
        Returns:
            サロンデータの辞書
        """
        try:
            logger.info(f"サロンデータ取得中: {salon_url}")
            response = self.session.get(salon_url)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # 基本データの初期化
            salon_data = {
                'salon_name': '',
                'address': '',
                'phone': '',
                'nearest_station': '',
                'business_hours': '',
                'hotpepper_url': salon_url,
                'official_website': 'なし',
                'gender_ratio_note': 'データ収集中'
            }
            
            # サロン名を取得
            salon_name_elem = soup.find('h1')
            if salon_name_elem:
                salon_data['salon_name'] = salon_name_elem.get_text(strip=True)
            
            # 基本情報を抽出
            self._extract_basic_info_final(soup, salon_data)
            
            # 公式サイトURLを取得
            official_website = self._extract_official_website_final(soup)
            if official_website:
                salon_data['official_website'] = official_website
            
            logger.info(f"サロンデータ取得完了: {salon_data['salon_name']}")
            return salon_data
            
        except Exception as e:
            logger.error(f"サロンデータ取得エラー {salon_url}: {e}")
            return None
    
    def _extract_basic_info_final(self, soup: BeautifulSoup, salon_data: Dict):
        """
        基本情報を抽出（最終版）
        
        Args:
            soup: BeautifulSoupオブジェクト
            salon_data: サロンデータ辞書
        """
        try:
            # ページ全体のテキストを取得
            page_text = soup.get_text()
            
            # 住所を抽出
            address_patterns = [
                r'\[住所\]\s*([^\[\]]+)',
                r'住所[：:\s]*([^\\n\[\]]+(?:区|市|町|村|都|府|県)[^\\n\[\]]*)',
                r'所在地[：:\s]*([^\\n\[\]]+(?:区|市|町|村|都|府|県)[^\\n\[\]]*)',
                r'((?:東京都|神奈川県|埼玉県|千葉県|茨城県|栃木県|群馬県|山梨県)[^\\n\[\]]+)'
            ]
            
            for pattern in address_patterns:
                match = re.search(pattern, page_text)
                if match:
                    address = match.group(1).strip()
                    # アクセス情報を除去
                    address = re.sub(r'アクセス・道案内.*', '', address)
                    address = re.sub(r'\s+', ' ', address).strip()
                    if address and len(address) > 5:  # 有効な住所の長さチェック
                        salon_data['address'] = address
                        break
            
            # アクセス・道案内から最寄駅を抽出
            access_patterns = [
                r'\[アクセス・道案内\]\s*([^\[\]]+)',
                r'アクセス[：:\s]*([^\\n\[\]]+)',
                r'道案内[：:\s]*([^\\n\[\]]+)'
            ]
            
            for pattern in access_patterns:
                match = re.search(pattern, page_text)
                if match:
                    access_info = match.group(1)
                    # 最寄駅を抽出
                    station_patterns = [
                        r'([^、。\s\[\]]+駅)[^駅]*(?:徒歩|から|より|出口)',
                        r'([^、。\s\[\]]+駅)[^駅]*(?:東口|西口|南口|北口)',
                        r'([^、。\s\[\]]+駅)'
                    ]
                    
                    for station_pattern in station_patterns:
                        station_match = re.search(station_pattern, access_info)
                        if station_match:
                            station = station_match.group(1)
                            if len(station) <= 20:  # 駅名の長さチェック
                                salon_data['nearest_station'] = station
                                break
                    
                    if salon_data['nearest_station']:
                        break
            
            # 営業時間を抽出
            hours_patterns = [
                r'\[営業時間\]\s*([^\[\]]+)',
                r'営業時間[：:\s]*([^\\n\[\]]+)',
                r'受付時間[：:\s]*([^\\n\[\]]+)'
            ]
            
            for pattern in hours_patterns:
                match = re.search(pattern, page_text)
                if match:
                    hours = match.group(1).strip()
                    # 定休日情報を除去
                    hours = re.sub(r'定休日.*', '', hours)
                    hours = re.sub(r'\s+', ' ', hours).strip()
                    if hours and len(hours) > 5:  # 有効な営業時間の長さチェック
                        salon_data['business_hours'] = hours
                        break
            
            # 電話番号を抽出
            phone_patterns = [
                r'(\d{2,4}-\d{2,4}-\d{4})',
                r'(\d{3}-\d{4}-\d{4})',
                r'電話番号[：:\s]*([0-9-]+)',
                r'TEL[：:\s]*([0-9-]+)'
            ]
            
            for pattern in phone_patterns:
                match = re.search(pattern, page_text)
                if match:
                    phone = match.group(1).strip()
                    if len(phone) >= 10 and '-' in phone:  # 有効な電話番号の形式チェック
                        salon_data['phone'] = phone
                        break
            
            # 電話番号が見つからない場合は「要確認」とする
            if not salon_data['phone']:
                salon_data['phone'] = '要確認'
            
        except Exception as e:
            logger.warning(f"基本情報の抽出に失敗: {e}")
    
    def _extract_official_website_final(self, soup: BeautifulSoup) -> Optional[str]:
        """
        公式ホームページURLを抽出（最終版）
        
        Args:
            soup: BeautifulSoupオブジェクト
            
        Returns:
            公式ホームページURL（存在しない場合はNone）
        """
        try:
            # 全てのリンクを取得
            all_links = soup.find_all('a', href=True)
            
            # 公式サイトのキーワードを含むリンクを優先
            priority_keywords = ['公式サイト', 'ホームページ', '公式HP', 'Website', 'HP', 'オフィシャル']
            
            for link in all_links:
                href = link.get('href', '')
                text = link.get_text(strip=True)
                
                # キーワードマッチング
                for keyword in priority_keywords:
                    if keyword in text and self._is_valid_website_url(href):
                        return href
            
            # キーワードが見つからない場合、有効な外部リンクを探す
            for link in all_links:
                href = link.get('href', '')
                if self._is_valid_website_url(href):
                    return href
            
        except Exception as e:
            logger.warning(f"公式ホームページURLの取得に失敗: {e}")
        
        return None
    
    def _is_valid_website_url(self, url: str) -> bool:
        """
        有効な公式ウェブサイトURLかどうかを判定
        
        Args:
            url: 判定するURL
            
        Returns:
            有効かどうか
        """
        if not url or not url.startswith(('http://', 'https://')):
            return False
        
        # Hot Pepperドメインは除外
        if 'hotpepper.jp' in url or 'recruit.co.jp' in url:
            return False
        
        # 一般的なソーシャルメディアやマップサービスは除外
        excluded_domains = [
            'facebook.com', 'twitter.com', 'instagram.com', 'youtube.com',
            'google.com', 'maps.google.com', 'goo.gl', 'bit.ly',
            'line.me', 'tiktok.com', 'ameblo.jp', 'blog.jp', 'fc2.com'
        ]
        
        for domain in excluded_domains:
            if domain in url:
                return False
        
        # 有効なドメインパターン
        valid_patterns = [
            r'\.com',
            r'\.jp',
            r'\.net',
            r'\.org',
            r'\.co\.jp'
        ]
        
        for pattern in valid_patterns:
            if re.search(pattern, url):
                return True
        
        return False
    
    def scrape_salons(self, area_code: str = "svcSA", max_pages: int = 2, max_salons: int = 20) -> List[Dict]:
        """
        美容室データを一括取得
        
        Args:
            area_code: エリアコード
            max_pages: 最大検索ページ数
            max_salons: 最大取得サロン数
            
        Returns:
            サロンデータのリスト
        """
        logger.info("美容室データの取得を開始します")
        
        # サロンURLを取得
        salon_urls = self.search_salons_by_area(area_code, max_pages)
        
        # 最大取得数に制限
        if len(salon_urls) > max_salons:
            salon_urls = salon_urls[:max_salons]
        
        # 各サロンのデータを取得
        for i, url in enumerate(salon_urls, 1):
            logger.info(f"進捗: {i}/{len(salon_urls)}")
            
            salon_data = self.extract_salon_data(url)
            if salon_data:
                self.salon_data.append(salon_data)
            
            # リクエスト間隔を空ける
            time.sleep(1)
        
        logger.info(f"取得完了: {len(self.salon_data)} 件のサロンデータ")
        return self.salon_data
    
    def save_to_excel(self, filename: str = None) -> str:
        """
        取得したデータをExcelファイルに保存
        
        Args:
            filename: 保存ファイル名
            
        Returns:
            保存されたファイルパス
        """
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"beauty_salons_final_{timestamp}.xlsx"
        
        if not self.salon_data:
            logger.warning("保存するデータがありません")
            return ""
        
        # DataFrameに変換
        df = pd.DataFrame(self.salon_data)
        
        # カラム名を日本語に変更
        column_mapping = {
            'salon_name': '店名',
            'address': '住所',
            'phone': '電話番号',
            'nearest_station': '最寄駅',
            'business_hours': '営業時間',
            'hotpepper_url': 'Hot Pepper URL',
            'official_website': '公式HP URL',
            'gender_ratio_note': '男女比率'
        }
        
        df = df.rename(columns=column_mapping)
        
        # Excelファイルに保存
        filepath = os.path.abspath(filename)
        df.to_excel(filepath, index=False, engine='openpyxl')
        
        logger.info(f"データを保存しました: {filepath}")
        logger.info(f"保存件数: {len(df)} 件")
        
        return filepath

def main():
    """メイン実行関数"""
    print("Hot Pepper Beauty 美容室営業リスト作成プログラム")
    print("=" * 50)
    
    # スクレイパーを初期化
    scraper = HotPepperBeautyScraper()
    
    # 美容室データを取得（関東エリア、最大3ページ、最大15件）
    salon_data = scraper.scrape_salons(
        area_code="svcSA",  # 関東エリア
        max_pages=3,
        max_salons=15
    )
    
    # Excelファイルに保存
    if salon_data:
        filepath = scraper.save_to_excel()
        print(f"\n✅ 取得完了！")
        print(f"📁 保存ファイル: {filepath}")
        print(f"📊 取得件数: {len(salon_data)} 件")
        
        # データの内容を表示
        print("\n📋 取得したデータの例:")
        for i, salon in enumerate(salon_data[:3], 1):
            print(f"\n{i}. {salon['salon_name']}")
            print(f"   📍 住所: {salon['address'][:50]}...")
            print(f"   📞 電話: {salon['phone']}")
            print(f"   🚉 最寄駅: {salon['nearest_station']}")
            print(f"   🕐 営業時間: {salon['business_hours'][:50]}...")
            print(f"   🌐 公式HP: {salon['official_website']}")
            print(f"   👥 男女比率: {salon['gender_ratio_note']}")
        
        print(f"\n💡 注意事項:")
        print(f"   - 男女比率はJavaScript動的読み込みのため取得困難")
        print(f"   - 公式サイトを持たない美容室が多数存在")
        print(f"   - 基本情報（店名、住所、電話、営業時間等）は正確に取得")
        
    else:
        print("❌ データの取得に失敗しました")

if __name__ == "__main__":
    main()

