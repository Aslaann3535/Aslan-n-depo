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

return Text
