-- Ward 13 ortak ayarları: hem sunucu hem istemci okur.
local Config = {
	GameName = "Ward 13",
	Version = "0.2.0",

	-- Oyuncular
	MaxPlayers = 4,
	MaxHealth = 3,
	RespawnTime = 5,
	InventorySlots = 6,

	-- Odalar
	RoomCount = 50,
	BossEvery = 10,
	RoomsBehind = 2, -- açılan kapının kaç oda gerisi silinmeden kalır
	WallHeight = 12,
	DoorWidth = 6,
	DoorHeight = 9,

	-- Hareket
	WalkSpeed = 12,
	SprintSpeed = 20,
	StaminaMax = 100,
	StaminaDrain = 22, -- koşarken saniyede azalan
	StaminaRegen = 14, -- dinlenirken saniyede dolan
	StaminaRecover = 30, -- tamamen biterse koşmak için bu kadar dolması gerekir

	-- Fener
	BatteryMax = 100,
	BatteryDrain = 0.8, -- fener açıkken saniyede azalan (yaklaşık 2 dakika)

	-- Sesler: Roblox'a yüklenen seslerin kimlikleri ("rbxassetid://..."). Boş olan ses çalınmaz.
	Sounds = {
		ElevatorClang = "",
		ElevatorRumble = "",
		DoorOpen = "",
		PromptPress = "",
	},
}

return Config
