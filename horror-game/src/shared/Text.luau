-- Oyundaki yazılar. İstemcide oyuncunun diline göre Türkçe ya da İngilizce döner, sunucuda İngilizce.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")

local STRINGS = {
	tr = {
		OpenDoor = "Aç",
		Sprint = "Koş",
		Flashlight = "Fener",
		Health = "CAN",
		Stamina = "NEFES",
		Battery = "PİL",
		Team = "TAKIM",
		ElevatorDown = "13. kata iniliyor...",
		ReachedEnd = "Doktorun odasını buldunuz...",
		AllDead = "Kimse kurtulamadı...",
		-- Menü
		Play = "OYNA",
		Maps = "HARİTALAR",
		Difficulty = "ZORLUK",
		CreateRoom = "ODA KUR",
		Select = "SEÇ",
		ChangeMap = "HARİTA DEĞİŞTİR",
		Locked = "KİLİTLİ",
		LockedHint = "Önceki haritayı bitir",
		ComingSoon = "YAKINDA",
		Close = "KAPAT",
		Room = "ODA",
		Invite = "DAVET ET",
		Invited = "DAVET EDİLDİ",
		Ready = "HAZIR",
		NotReady = "HAZIR DEĞİL",
		Start = "BAŞLAT",
		Leave = "ODADAN ÇIK",
		Kick = "AT",
		Host = "KURUCU",
		LobbyPlayers = "LOBİDEKİ OYUNCULAR",
		NoLobbyPlayers = "Lobide davet edilecek kimse yok",
		InviteFrom = "%s seni odasına davet ediyor",
		Accept = "KABUL ET",
		Decline = "REDDET",
		WaitingHost = "Kurucunun başlatması bekleniyor",
		WaitingReady = "Herkesin hazır olması bekleniyor",
		NotUnlocked = "%s bu haritayı henüz açmadı",
		MapCompleted = "Harita tamamlandı! Sıradaki harita açıldı.",
	},
	en = {
		OpenDoor = "Open",
		Sprint = "Sprint",
		Flashlight = "Flashlight",
		Health = "HEALTH",
		Stamina = "STAMINA",
		Battery = "BATTERY",
		Team = "TEAM",
		ElevatorDown = "Going down to the 13th floor...",
		ReachedEnd = "You found the doctor's office...",
		AllDead = "Nobody made it out...",
		Play = "PLAY",
		Maps = "MAPS",
		Difficulty = "DIFFICULTY",
		CreateRoom = "CREATE ROOM",
		Select = "SELECT",
		ChangeMap = "CHANGE MAP",
		Locked = "LOCKED",
		LockedHint = "Finish the previous map",
		ComingSoon = "COMING SOON",
		Close = "CLOSE",
		Room = "ROOM",
		Invite = "INVITE",
		Invited = "INVITED",
		Ready = "READY",
		NotReady = "NOT READY",
		Start = "START",
		Leave = "LEAVE ROOM",
		Kick = "KICK",
		Host = "HOST",
		LobbyPlayers = "PLAYERS IN LOBBY",
		NoLobbyPlayers = "Nobody in the lobby to invite",
		InviteFrom = "%s invited you to their room",
		Accept = "ACCEPT",
		Decline = "DECLINE",
		WaitingHost = "Waiting for the host to start",
		WaitingReady = "Waiting for everyone to be ready",
		NotUnlocked = "%s hasn't unlocked this map yet",
		MapCompleted = "Map completed! The next map is unlocked.",
	},
}

local Text = {}

function Text.language(): string
	if RunService:IsClient() then
		local player = Players.LocalPlayer
		if player and string.sub(string.lower(player.LocaleId), 1, 2) == "tr" then
			return "tr"
		end
	end
	return "en"
end

function Text.get(key: string): string
	local strings = STRINGS[Text.language()]
	return strings[key] or STRINGS.en[key] or key
end

-- { tr = ..., en = ... } biçimindeki bir yazıyı oyuncunun diline göre seçer.
function Text.pick(localized: { tr: string, en: string }): string
	return if Text.language() == "tr" then localized.tr else localized.en
end

return Text
