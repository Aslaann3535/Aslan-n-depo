-- İstemci girişi. Şimdilik sadece Rojo bağlantısının çalıştığını gösterir.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))

print(`[{Config.GameName}] İstemci çalışıyor. Sürüm {Config.Version}`)
