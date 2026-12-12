-- Sunucu girişi: şablondan kalan zemini temizler, RemoteEvent'leri kurar, lobiyi ve oyun akışını başlatır.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local Remotes = require(Shared:WaitForChild("Remotes"))

local Server = script.Parent
local GameService = require(Server:WaitForChild("GameService"))
local Lobby = require(Server:WaitForChild("Lobby"))
local PlayerService = require(Server:WaitForChild("PlayerService"))

-- Baseplate şablonunun zemini ve doğma noktası odaların içine denk gelir; oyun açılınca kaldırılır.
for _, name in { "Baseplate", "SpawnLocation" } do
	local leftover = workspace:FindFirstChild(name)
	if leftover then
		leftover:Destroy()
	end
end

Remotes.init()
Lobby.build()
GameService.init()
PlayerService.init()

print(`[{Config.GameName}] Sunucu çalışıyor. Sürüm {Config.Version}`)
