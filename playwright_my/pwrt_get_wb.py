import logging
import re
import random
from time import sleep
from playwright.async_api import async_playwright, expect
from bs4 import BeautifulSoup
import asyncio

async def scroll_to_bottom(page, max_rounds=20):
    previous_height = 0

    for _ in range(max_rounds):
        height = await page.evaluate("document.body.scrollHeight")
        if height == previous_height:
            break

        previous_height = height
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await page.wait_for_timeout(1000)


async def fetch_page_content(page):
    """Переходит на страницу, делает скриншот и возвращает её содержимое."""
    await page.goto('https://www.wildberries.ru/lk/basket')
    await asyncio.sleep(random.randint(90, 120))
    # Ожидание загрузки нужного селектора
    # Делаем скриншот
    await asyncio.sleep(random.randint(5, 10))
    await page.screenshot(path='basket_screenshot2.png', full_page=True)
    try:

        await scroll_to_bottom(page)
        await asyncio.sleep(random.randint(15, 40))

        #await page.wait_for_selector('.basket-section__header', timeout=70000)
        #await asyncio.sleep(random.randint(40, 60))
        # Делаем скриншот
        await page.screenshot(path='basket_screenshot.png', full_page=True)
    except Exception as e:
        logging.error(f"Ошибка при ожидании селектора: {e}")
    return await page.content()


async def extract_data(soup):
    """Извлекает данные из HTML."""
    items = []
    product_blocks = soup.find_all('div', class_="listItemWrap--Um_VB j-b-basket-item")

    for block in product_blocks:
        try:
            # Извлечение названия товара и его ссылки
            links = block.find_all("a")

            item_link = next(
                (
                    a for a in links
                    if "img-plug" in a.get("class", [])
                       and any(cls.startswith("goodImg--") for cls in a.get("class", []))
                ),
                None
            )

            if item_link is None:
                item_link = next(
                    (
                        a for a in links
                        if any(cls.startswith("goodInfoTitle--") for cls in a.get("class", []))
                    ),
                    None
                )
            name = item_link.get('title') or ''
            if not name:
                img = item_link.find('img')
                name = img.get('alt') if img and img.get('alt') else ''
            if not name:
                name_span = block.find('span', class_="good-info__good-name")
                name = name_span.get_text(strip=True) if name_span else ''
            if not name:
                name = 'Не задано'
            name = name.replace(', ', ' ').strip()
            cod1s = item_link.get('href').split('/')[4] if item_link else 'Не задано'
            characteristicid = item_link.get('href').split('=')[-1] if item_link else 'Не задано'

            # Извлечение цен — ищем все элементы внутри блока, где может быть цена
            price_elems = block.select(
                '.list-item__price-wallet, '
                '.list-item__price-new, '
                '.list-item__price, '
                '[class*="listItemPriceWallet--"]'
            )  # расширенный селектор
            prices = []
            for el in price_elems:
                text = el.get_text(separator=' ', strip=True)
                m = re.search(r'(\d[\d\s]*)', text)  # находит число с возможными неразрывными пробелами
                if m:
                    num = int(m.group(1).replace('\xa0', '').replace(' ', ''))
                    prices.append(num)

            price = min(prices) if prices else 0

            items.append({
                'keys': f"{cod1s}-{characteristicid}",
                'name': name,
                'prices': price,
                'qty': 5,
                'size': characteristicid
            })
        except (ValueError, KeyError) as e:
            logging.error(f"Ошибка при извлечении данных: {e}")

    return items


async def superdata():
    sup = []

    async with async_playwright() as p:
        ''' СТАРОЕ
        browser = await p.chromium.launch(headless=True, args=[
            '--disable-blink-features=AutomationControlled',
            '--no-sandbox',
            '--disable-setuid-sandbox',
            '--disable-infobars',
            '--disable-extensions',
            '--window-size=1920,1080'
        ])
        context = await browser.new_context(
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/152.0.0.0 Safari/537.36',
            storage_state='state.json'
        )
        '''

        #Новое
        context = await p.chromium.launch_persistent_context(
            user_data_dir="./wb-profile",
            headless=True,  # для первого входа и проверки
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/152.0.0.0 Safari/537.36',
            args=[
                '--disable-blink-features=AutomationControlled',
                '--no-sandbox',
                '--disable-setuid-sandbox',
                '--disable-infobars',
                '--disable-extensions',
                '--window-size=1920,1080'
            ],
        )

        #await page.evaluate("navigator.__proto__.webdriver = undefined")

        try:
            page = await context.new_page()
            content = await fetch_page_content(page)
            #await asyncio.sleep(120)
            soup = BeautifulSoup(content, 'html.parser')
            sup = await extract_data(soup)
            #print(sup)
            #await context.storage_state(path='state.json')
        except Exception as e:
            logging.error(f"Произошла ошибка: {e}")
        finally:
            #await browser.close()
            await context.close()

    return sup


if __name__ == "__main__":
    asyncio.run(superdata())
