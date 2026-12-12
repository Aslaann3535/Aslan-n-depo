-- Sunucu girişi. Şimdilik sadece Rojo bağlantısının çalıştığını gösterir.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))

print(`[{Config.GameName}] Sunucu çalışıyor. Sürüm {Config.Version}`)
