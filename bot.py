from dotenv import load_dotenv
import os
import discord
from discord.ext import commands, tasks
from discord.ui import Button, View
import random
import asyncio
from datetime import datetime, timedelta

load_dotenv()

TOKEN = os.getenv("TOKEN")

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True

bot = commands.Bot(command_prefix="R!", intents=intents)
bot.remove_command('help')

korunan_kanallar = set()
otorol_id = None
sayac_kanal_id = None

ekonomi_veri = {}
satilik_rol_id = None
aktif_cekilisler = {}
ses_sureleri = {}
sureli_roller = {}
@tasks.loop(minutes=1)
async def rol_sure_kontrol():
    simdi = datetime.now()
    silinecekler = []
    for (u_id, r_id), bitis in list(sureli_roller.items()):
        if simdi >= bitis:
            for guild in bot.guilds:
                member = guild.get_member(u_id)
                rol = guild.get_role(r_id)
                if member and rol and rol in member.roles:
                    try:
                        await member.remove_roles(rol)
                        try:
                            await member.send(f"⚠️ **{guild.name}** sunucusundan satın aldığın `{rol.name}` rolünün 7 günlük süresi bittiği için geri alındı kanka!")
                        except discord.Forbidden:
                            pass
                    except discord.Forbidden:
                        print(f"Hata: {member.name} üzerinden {rol.name} rolü yetki yetersizliğinden alınamadı.")
            silinecekler.append((u_id, r_id))
    for anahtar in silinecekler:
        if anahtar in sureli_roller:
            del sureli_roller[anahtar]
class CekilisButonlari(View):
    def __init__(self, cekilis_id, kurucu_id):
        super().__init__(timeout=None)
        self.cekilis_id = str(cekilis_id)
        self.kurucu_id = kurucu_id

    @discord.ui.button(label="🎉 Çekilişe Katıl", style=discord.ButtonStyle.success, custom_id="katil_buton")
    async def katil(self, interaction: discord.Interaction, button: Button):
        if self.cekilis_id not in aktif_cekilisler:
            await interaction.response.send_message("❌ Kanka bu çekiliş zaten bitmiş veya kapatılmış!", ephemeral=True)
            return
        katilimcilar = aktif_cekilisler[self.cekilis_id]["katilimcilar"]
        if interaction.user.id in katilimcilar:
            await interaction.response.send_message("⚠️ Kanka çekilişe zaten katılmışsın, şansını zorlama!", ephemeral=True)
            return
        katilimcilar.append(interaction.user.id)
        await interaction.response.send_message("🎉 Harika kanka! Çekilişe başarıyla kaydoldun, bol şans!", ephemeral=True)

    @discord.ui.button(label="🛑 Çekilişi İptal Et", style=discord.ButtonStyle.danger, custom_id="bitir_buton")
    async def bitir(self, interaction: discord.Interaction, button: Button):
        if interaction.user.id != self.kurucu_id:
            await interaction.response.send_message("❌ Kanka bu butona sadece çekilişi başlatan yetkili basabilir!", ephemeral=True)
            return
        if self.cekilis_id in aktif_cekilisler:
            aktif_cekilisler[self.cekilis_id]["erken_kapandi"] = True
            await interaction.response.send_message("✅ Çekiliş iptal ediliyor kanka...", ephemeral=True)
            await cekilis_bitir(self.cekilis_id)
        else:
            await interaction.response.send_message("❌ Bu çekiliş zaten aktif değil kanka!", ephemeral=True)


@bot.event
async def on_ready():
    print(f'{bot.user.name} aktif!')
    if not rol_sure_kontrol.is_running():
        rol_sure_kontrol.start()
@bot.event
async def on_member_join(member):
    global otorol_id, sayac_kanal_id
    if otorol_id:
        rol = member.guild.get_role(otorol_id)
        if rol:
            try:
                await member.add_roles(rol)
            except discord.Forbidden:
                pass
    if sayac_kanal_id:
        kanal = member.guild.get_channel(sayac_kanal_id)
        if kanal:
            await kanal.send(f"📥 **{member.mention}** sunucuya katıldı! Toplam **{member.guild.member_count}** kişi olduk kanka! 🚀")


@bot.event
async def on_member_remove(member):
    global sayac_kanal_id
    if sayac_kanal_id:
        kanal = member.guild.get_channel(sayac_kanal_id)
        if kanal:
            await kanal.send(f"📤 **{member.display_name}** sunucudan ayrıldı. Toplam **{member.guild.member_count}** kişi kaldık kanka. 😔")


@bot.event
async def on_voice_state_update(member, before, after):
    simdi = datetime.now()
    
    if before.channel != after.channel:
        if before.channel and not before.bot:
            giris_zamani = ses_sureleri.pop(member.id, None)
            if giris_zamani:
                gecen_sure = simdi - giris_zamani
                dakika = int(gecen_sure.total_seconds() / 60)
                if dakika > 0:
                    kazanc = dakika * 20
                    if member.id not in ekonomi_veri:
                        ekonomi_veri[member.id] = {"bakiye": 0, "son_gunluk": None}
                    ekonomi_veri[member.id]["bakiye"] += kazanc
                    try:
                        await member.send(f"🎙️ Kanka, sesli kanalda **{dakika} dakika** geçirdiğin için hesabına **{kazanc} RCoin** eklendi! 💰")
                    except discord.Forbidden:
                        pass
        
        if after.channel and not after.bot:
            ses_sureleri[member.id] = simdi
@bot.event
async def on_message(message):
    if message.author.bot:
        return

    if message.channel.id in korunan_kanallar:
        if not message.attachments:
            await message.delete()
            uyari = await message.channel.send(f"{message.author.mention}, bu kanalda sadece fotoğraf veya video paylaşabilirsin! ❌")
            await uyari.delete(delay=3)
            return

    mesaj_icerik = message.content.strip().lower()
    selamlar = ["sa", "selam", "selamun aleyküm", "selamün aleyküm", "slm"]
    if mesaj_icerik in selamlar:
        await message.reply(f"Aleykümselam {message.author.mention}, hoş geldin kanka! 🚀")

    user_id = message.author.id
    if user_id not in ekonomi_veri:
        ekonomi_veri[user_id] = {"bakiye": 0, "son_gunluk": None}
    ekonomi_veri[user_id]["bakiye"] += 5

    await bot.process_commands(message)


@bot.command()
async def sa(ctx):
    await ctx.send(f"Aleykümselam {ctx.author.mention}, hoş geldin kanka!")


@bot.command()
@commands.has_permissions(manage_messages=True)
async def sil(ctx, miktar: int):
    await ctx.channel.purge(limit=miktar + 1)
    bilgi_mesaji = await ctx.send(f"🗑️ Kanka, {miktar} adet mesajı uçurdum!")
    await bilgi_mesaji.delete(delay=3)


@sil.error
async def sil_hatasi(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("Kanka bu komutu kullanmak için `Mesajları Yönet` yetkin olmalı! ❌")
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send("Kanka kaç mesaj sileceğimi yazmadın! Örnek: `R!sil 10` ❌")
    elif isinstance(error, commands.BadArgument):
        await ctx.send("Kanka lütfen silinecek mesaj sayısı için bir **rakam** gir! ❌")
@bot.command()
@commands.has_permissions(manage_channels=True)
async def galerikoruma(ctx, kanal: discord.TextChannel):
    korunan_kanallar.add(kanal.id)
    await ctx.send(f"✅ {kanal.mention} için galeri koruması başarıyla açıldı!")


@bot.command()
@commands.has_permissions(manage_channels=True)
async def galerikorumakapat(ctx, kanal: discord.TextChannel):
    if kanal.id in korunan_kanallar:
        korunan_kanallar.remove(kanal.id)
        await ctx.send(f"🔓 {kanal.mention} için galeri koruması kapatıldı!")
    else:
        await ctx.send(f"❌ {kanal.mention} kanalında zaten aktif bir koruma yok!")


@bot.command()
@commands.has_permissions(manage_roles=True)
async def otorol(ctx, rol: discord.Role):
    global otorol_id
    otorol_id = rol.id
    await ctx.send(f"✅ Otomatik verilecek rol {rol.mention} olarak ayarlandı!")


@bot.command()
@commands.has_permissions(manage_roles=True)
async def otorolkapat(ctx):
    global otorol_id
    if otorol_id:
        otorol_id = None
        await ctx.send("🔓 Otomatik rol sistemi kapatıldı!")
    else:
        await ctx.send(f"❌ Otomatik rol sistemi zaten kapalı!")


@bot.command()
@commands.has_permissions(manage_channels=True)
async def sayaçayarla(ctx, kanal: discord.TextChannel):
    global sayac_kanal_id
    sayac_kanal_id = kanal.id
    await ctx.send(f"✅ Sayaç bildirim kanalı {kanal.mention} olarak ayarlandı kanka!")


@bot.command()
@commands.has_permissions(manage_channels=True)
async def sayaçkapat(ctx):
    global sayac_kanal_id
    if sayac_kanal_id:
        sayac_kanal_id = None
        await ctx.send("🔓 Sayaç bildirimleri başarıyla kapatıldı kanka!")
    else:
        await ctx.send(f"❌ Sayaç sistemi zaten kapalı kanka!")


@bot.command()
async def profil(ctx):
    user_id = ctx.author.id
    cuzdan = ekonomi_veri.get(user_id, {}).get("bakiye", 0)
    embed = discord.Embed(title=f"👤 {ctx.author.display_name} Profili", color=discord.Color.blue())
    embed.set_thumbnail(url=ctx.author.avatar.url if ctx.author.avatar else ctx.author.default_avatar.url)
    embed.add_field(name="💰 RCoin Hesabın:", value=f"`{cuzdan} RCoin`", inline=True)
    embed.add_field(name="📅 Katılım Tarihi:", value=f"`{ctx.author.joined_at.strftime('%d.%m.%Y')}`", inline=True)
    await ctx.send(embed=embed)


@bot.command()
@commands.has_permissions(manage_guild=True)
async def çekilişaç(ctx, kazanan_sayisi: int, sure_dk: int, *, odul: str):
    str_id = str(ctx.message.id)
    view = CekilisButonlari(str_id, ctx.author.id)
    msg = await ctx.send(f"🎉 **ÇEKİLİŞ BAŞLADI** 🎉\n🎁 Ödül: **{odul}**\n👥 Kazanan Sayısı: `{kazanan_sayisi}`\n⏱️ Süre: `{sure_dk} dakika`\n\nKatılmak için aşağıdaki **Çekilişe Katıl** butonuna bas kanka!", view=view)
    aktif_cekilisler[str_id] = {"bitis": datetime.now() + timedelta(minutes=sure_dk), "kazanan": kazanan_sayisi, "odul": odul, "mesaj": msg, "katilimcilar": [], "erken_kapandi": False}
    await asyncio.sleep(sure_dk * 60)
    if str_id in aktif_cekilisler:
        await cekilis_bitir(str_id)


async def cekilis_bitir(mesaj_id):
    veri = aktif_cekilisler.pop(str(mesaj_id), None)
    if not veri:
        return
    msg = veri["mesaj"]
    
    if veri["erken_kapandi"]:
        await msg.channel.send(f"🛑 **{veri['odul']}** çekilişi yetkili tarafından **iptal edildi kanka!** Kazanan seçilmedi.")
        return

    katilimci_idler = veri["katilimcilar"]
    kullanicilar = []
    for u_id in katilimci_idler:
        u = msg.guild.get_member(u_id)
        if u and not u.bot:
            kullanicilar.append(u)
            
    if len(kullanicilar) < veri["kazanan"]:
        await msg.channel.send(f"❌ **{veri['odul']}** çekilişine yeterli katılım olmadığı için çekiliş iptal oldu kanka.")
        return
        
    kazananlar = random.sample(kullanicilar, veri["kazanan"])
    mentions = ", ".join([k.mention for k in kazananlar])
    await msg.channel.send(f"🎉 **Çekiliş Sonuçlandı!**\n🎁 **{veri['odul']}** çekilişini kazananlar: {mentions} 🚀")
@bot.command()
async def zenginler(ctx):
    sirali = sorted(ekonomi_veri.items(), key=lambda x: x[1].get("bakiye", 0) if isinstance(x[1], dict) else 0, reverse=True)[:10]
    if not sirali:
        await ctx.send("📈 Sunucuda henüz parası olan kimse yok kanka!")
        return
    embed = discord.Embed(title="🏆 Sunucu RCoin Zenginler Listesi", color=discord.Color.gold())
    for i, (u_id, veri) in enumerate(sirali, 1):
        uye = ctx.guild.get_member(u_id)
        isim = uye.display_name if uye else f"Eski Üye ({u_id})"
        bakiye = veri.get("bakiye", 0) if isinstance(veri, dict) else 0
        embed.add_field(name=f"{i}. {isim}", value=f"`{bakiye} RCoin`", inline=False)
    await ctx.send(embed=embed)


@bot.command()
async def market(ctx):
    global satilik_rol_id
    rol = ctx.guild.get_role(satilik_rol_id) if satilik_rol_id else None
    rol_isim = rol.mention if rol else "Ayarlanmadı"
    embed = discord.Embed(title="🏪 RCoin Alışveriş Marketi", color=discord.Color.green())
    embed.add_field(name="🎒 Satılık Öğe:", value=f"{rol_isim} (Fiyat: `5000 RCoin`)", inline=False)
    embed.set_footer(text="Satın alınan roller 7 GÜN geçerlidir kanka!")
    await ctx.send(embed=embed)


@bot.command()
@commands.has_permissions(manage_roles=True)
async def satınalayarla(ctx, rol: discord.Role):
    global satilik_rol_id
    satilik_rol_id = rol.id
    await ctx.send(f"✅ Market ürünü başarıyla {rol.mention} olarak ayarlandı kanka!")


@bot.command()
async def satınal(ctx):
    global satilik_rol_id
    if not satilik_rol_id:
        await ctx.send("❌ Market ürünü henüz kurucu tarafından ayarlanmamış kanka!")
        return
    rol = ctx.guild.get_role(satilik_rol_id)
    if not rol:
        await ctx.send("❌ Satılacak rol sunucuda bulunamadı!")
        return
    if rol in ctx.author.roles:
        await ctx.send("❌ Kanka bu rol sende zaten var!")
        return
    user_id = ctx.author.id
    bakiye = ekonomi_veri.get(user_id, {}).get("bakiye", 0)
    if bakiye < 5000:
        await ctx.send(f"❌ Fakir geldik fakir gideceğiz kanka! Yetersiz bakiye. Sende `{bakiye} RCoin` var, rol `5000 RCoin`!")
        return
    ekonomi_veri[user_id]["bakiye"] -= 5000
    try:
        await ctx.author.add_roles(rol)
        sureli_roller[(user_id, rol.id)] = datetime.now() + timedelta(days=7)
        await ctx.send(f"🎉 Başarıyla `{rol.name}` rolünü 7 GÜNLÜĞÜNE satın aldın kanka! Süren başladı.")
    except discord.Forbidden:
        await ctx.send("❌ Botun yetkisi bu rolü vermeye yetmiyor kanka!")


@bot.command()
async def günlüködül(ctx):
    user_id = ctx.author.id
    if user_id not in ekonomi_veri:
        ekonomi_veri[user_id] = {"bakiye": 0, "son_gunluk": None}
    son_alma = ekonomi_veri[user_id]["son_gunluk"]
    simdi = datetime.now()
    if son_alma and simdi - son_alma < timedelta(days=1):
        kalan = timedelta(days=1) - (simdi - son_alma)
        saat, kalan_sn = divmod(kalan.seconds, 3600)
        dakika = kalan_sn // 60
        await ctx.send(f"❌ Kanka açgözlülük yapma! Günlük ödülünü zaten aldın. Tekrar almak için `{saat} saat {dakika} dakika` beklemelisin!")
        return
    odul = random.randint(50, 300)
    ekonomi_veri[user_id]["bakiye"] += odul
    ekonomi_veri[user_id]["son_gunluk"] = simdi
    await ctx.send(f"💰 Harika kanka! Günlük hediyenden şansına `{odul} RCoin` çıktı ve hesabına eklendi!")


@bot.command()
@commands.has_permissions(administrator=True)
async def rcoinekleyetkili(ctx, miktar: int):
    user_id = ctx.author.id
    if user_id not in ekonomi_veri:
        ekonomi_veri[user_id] = {"bakiye": 0, "son_gunluk": None}
    ekonomi_veri[user_id]["bakiye"] += miktar
    await ctx.send(f"🛠️ `Deneme Modu`: Hesabına başarıyla `{miktar} RCoin` eklendi kurucum!")


@bot.command()
@commands.has_permissions(administrator=True)
async def rcoinsilyetkili(ctx, miktar: int):
    user_id = ctx.author.id
    if user_id not in ekonomi_veri:
        ekonomi_veri[user_id] = {"bakiye": 0, "son_gunluk": None}
    ekonomi_veri[user_id]["bakiye"] = max(0, ekonomi_veri[user_id]["bakiye"] - miktar)
    await ctx.send(f"🛠️ `Deneme Modu`: Hesabından başarıyla `{miktar} RCoin` silindi kurucum!")


@bot.command(aliases=['yardım'])
async def yardim(ctx):
    embed = discord.Embed(title="📋 RBot Gelişmiş Komut ve Yardım Menüsü", color=discord.Color.purple())
    embed.add_field(name="🛠️ Yönetim & Koruma:", value="`R!sil [sayı]` - Mesaj temizler.\n`R!galerikoruma [#kanal]` - Sadece görsel izni verir.\n`R!galerikorumakapat [#kanal]` - Galeri korumasını kapatır.\n`R!otorol [@rol]` - Gelenlere otomatik rol tanımlar.\n`R!otorolkapat` - Oto-rolü kapatır.", inline=False)
    embed.add_field(name="📈 Sayaç & Profil:", value="`R!sayaçayarla [#kanal]` - Giriş-çıkış sayacını açar.\n`R!sayaçkapat` - Sayacı kapatır.\n`R!profil` - Kullanıcı kartını ve bakiyeni listeler.", inline=False)
    embed.add_field(name="🎁 Etkinlik & Çekiliş:", value="`R!çekilişaç [kazanan] [süre_dk] [ödül]` - Butonlu çekiliş başlatır. Mesaj altındaki butonla anında iptal edilebilir.", inline=False)
    embed.add_field(name="💰 RCoin Ekonomi Sistemi:", value="`R!zenginler` - Para sıralamasını gösterir.\n`R!market` - Alışveriş dükkanını listeler.\n`R!satınalayarla [@rol]` - Satılacak rolü belirler.\n`R!satınal` - Belirlenen rolü satın alır.\n`R!günlüködül` - Günlük ücretsiz RCoin verir.\n`R!rcoinekleyetkili` / `R!rcoinsilyetkili` - Kurucu para test komutları.", inline=False)
    embed.set_footer(text="Yazılan her yazı 5, seslide her 1 dakika 20 RCoin kazandırır! Prefix: R!")
    await ctx.send(embed=embed)

bot.run(TOKEN)
