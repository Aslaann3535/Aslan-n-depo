-- Oyuncunun açtığı haritaları DataStore'da tutar. UnlockedMaps özelliği: açılmış en yüksek harita sırası (1 = ilk harita).
-- Studio'da "Enable Studio Access to API Services" kapalıysa kayıt çalışmaz; oyun yine açılır, ilerleme kaydedilmez.
local DataStoreService = game:GetService("DataStoreService")
local Players = game:GetService("Players")

local STORE_NAME = "Ward13Progress_v1"

local ProgressService = {}

local store: DataStore? = nil

local function key(player: Player): string
	return `player_{player.UserId}`
end

local function load(player: Player)
	player:SetAttribute("UnlockedMaps", 1)
	if not store then
		return
	end
	local ok, data = pcall(function()
		return (store :: DataStore):GetAsync(key(player))
	end)
	if ok and typeof(data) == "table" and typeof(data.unlocked) == "number" then
		player:SetAttribute("UnlockedMaps", math.max(1, data.unlocked))
	elseif not ok then
		warn(`[Ward 13] İlerleme yüklenemedi ({player.Name}): {data}`)
	end
end

local function save(player: Player)
	if not store then
		return
	end
	local unlocked = player:GetAttribute("UnlockedMaps") or 1
	local ok, err = pcall(function()
		(store :: DataStore):UpdateAsync(key(player), function(old)
			local previous = if typeof(old) == "table" and typeof(old.unlocked) == "number" then old.unlocked else 1
			return { unlocked = math.max(previous, unlocked) }
		end)
	end)
	if not ok then
		warn(`[Ward 13] İlerleme kaydedilemedi ({player.Name}): {err}`)
	end
end

function ProgressService.isUnlocked(player: Player, order: number): boolean
	return (player:GetAttribute("UnlockedMaps") or 1) >= order
end

-- Bir haritayı bitiren oyuncu için sonraki haritayı açar.
function ProgressService.completeMap(player: Player, order: number)
	local unlocked = player:GetAttribute("UnlockedMaps") or 1
	if order + 1 > unlocked then
		player:SetAttribute("UnlockedMaps", order + 1)
		task.spawn(save, player)
	end
end

function ProgressService.init()
	local ok, result = pcall(function()
		return DataStoreService:GetDataStore(STORE_NAME)
	end)
	if ok then
		store = result
	else
		warn(`[Ward 13] DataStore kullanılamıyor, ilerleme kaydedilmeyecek: {result}`)
	end

	Players.PlayerAdded:Connect(load)
	for _, player in Players:GetPlayers() do
		task.spawn(load, player)
	end
	Players.PlayerRemoving:Connect(save)
	game:BindToClose(function()
		for _, player in Players:GetPlayers() do
			save(player)
		end
	end)
end

return ProgressService
