import asyncio
import pandas as pd
import os
from telethon import TelegramClient
from collections import defaultdict
from telethon.tl.types import MessageMediaPhoto

try:
    df = pd.read_csv('chanel_dataset.csv') 
except Exception:
    df = pd.DataFrame(columns=["title", "price", "link", "image", "size", "condition", "name"])
    df.to_csv('chanel_dataset.csv', index=False)

client = TelegramClient('session', 22225297, 'bd0e6bebc146f538c306b3daf4584e5e')

async def parse_auction_channel(channel_username):
    save_path = f'./auction_data/{channel_username}/'
    os.makedirs(save_path, exist_ok=True)
    all_data = []

    album_groups = defaultdict(list)
    current_group_id = None
    current_album = []

    async with client:
        async for message in client.iter_messages(channel_username, limit=None):
            if message.grouped_id and message.grouped_id != current_group_id:
                if current_album:
                    album_groups[current_group_id].extend(current_album)
                current_group_id = message.grouped_id
                current_album = [message]
            elif not message.grouped_id:
                if current_album:
                    album_groups[current_group_id].extend(current_album)
                    current_album = []
                current_group_id = None
                if message.media and isinstance(message.media, MessageMediaPhoto):
                    await download_and_save_single(message, save_path, all_data, channel_username)
            else:
                current_album.append(message)

        if current_album:
            album_groups[current_group_id].extend(current_album)

        for group_id, messages in album_groups.items():
            album_dir = f'{save_path}album_{group_id}/'
            os.makedirs(album_dir, exist_ok=True)
            album_paths = []
            for msg in messages:
                if msg.media and isinstance(msg.media, MessageMediaPhoto):
                    photo_filename = f'{album_dir}photo_{msg.id}.jpg'
                    await msg.download_media(file=photo_filename)
                    album_paths.append(photo_filename)
                    print(f'Альбом {group_id}, фото {msg.id} сохранено')
            
            if album_paths:
                message_data = {
                    'title': messages[0].message or '',  
                    'price': '', 
                    'link': f'<https://t.me/{channel_username}/{messages>[0].id}',
                    'image': album_paths[0],
                    'size': '',
                    'condition': 'used', 
                    'name': channel_username
                }
                all_data.append(message_data)

        return all_data

async def parse_key_features(message, channel_username):
    text = message.message
    if channel_username in ['cartelua_shoes', 'Frenzy_auction']:
        entities = [ent.strip() for ent in text.split('\n')]
    elif channel_username == 'jirniy_auction':
        entities = [ent.strip() for ent in text.split('·')]
    if channel_username == 'cartelua_shoes':
        title = entities[1]
    else:
        title_entities = [x for x in entities if 'Назва' in x and ':' in x]
        title = title_entities[0].split(':', 1)[1].strip() if title_entities else ''
    size_entities = [x for x in entities if 'Розмір' in x and ':' in x]
    size = size_entities[0].split(':', 1)[1].strip() if size_entities else ''
    color_entities = [x for x in entities if 'Колір' in x and ':' in x]
    color = color_entities[0].split(':', 1)[1].strip() if color_entities else ''
    price_entities = [x for x in entities if 'Викуп' in x and ':' in x]
    price_maybe = price_entities[0].split(':', 1)[1].strip() if price_entities else ''
    try:
        price = int(price_maybe)
    except ValueError:
        if getattr(message, 'replies', None) and getattr(message.replies, 'channel_id', None):
            async with client:
                async for reply in client.iter_messages(message.replies.channel_id, reply_to=message.id):
                    pass
                
                if price is None:
                    return []
        else:
            return []

    return [title, price, size, color]

async def download_and_save_single(message, save_path, all_data, channel_username):
    if message.media and isinstance(message.media, MessageMediaPhoto):
        photo_filename = f'{save_path}photo_{message.id}.jpg'
        await message.download_media(file=photo_filename)
        features = await parse_key_features(message, channel_username)
        if features:
            message_data = {
                'title': features[0],
                'price': features[1],
                'link': '', 
                'image': photo_filename,
                'size': features[2],
                'condition': 'used',
                'color': features[3],
            }
            all_data.append(message_data)
            print(f'Пост {message.id}: фото сохранено')

async def main():
    channels = ['Frenzy_auction', 'jirniy_auction', 'cartelua_shoes']
    global df
    for channel in channels:
        print(f'Парсинг канала {channel}...')
        data = await parse_auction_channel(channel)
        print(f'Парсинг завершён, собрано {len(data)} постов из канала {channel}')
        
        new_df = pd.DataFrame(data)
        df = pd.concat([df, new_df], ignore_index=True)
    
    df.to_csv('chanel_dataset.csv', index=False)
    print('Все данные сохранены в chanel_dataset.csv')

if __name__ == '__main__':
    asyncio.run(main())
