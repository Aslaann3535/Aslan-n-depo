-- Sunucu ile istemci arasındaki RemoteEvent'ler. Sunucu init() ile oluşturur, istemci get() ile bekler.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local NAMES = {
	"ToggleFlashlight", -- istemci -> sunucu: feneri aç/kapa
	"Party", -- istemci -> sunucu: oda işlemleri (action, ...)
	"PartyState", -- sunucu -> istemci: odanın son hali (ya da nil)
	"PartyInvite", -- sunucu -> istemci: davet (partyId, davet edenin adı)
	"Elevator", -- sunucu -> istemci: asansör kapanma animasyonu
	"Notify", -- sunucu -> istemci: ekranda yazı (Text anahtarı, isteğe bağlı %s değeri; "@Anahtar" ise o da çevrilir)
	"ShowPlan", -- sunucu -> istemci: kanadın kat planı (WingBuilder.planData)
	"Caught", -- sunucu -> istemci: yaratık seni yakaladı (yaratığın modeli)
	"Hide", -- sunucu -> istemci: dolaba girdin/çıktın (true, dolap | false); istemci -> sunucu: dolaptan çık
	"Noise", -- sunucu -> istemci: çok ses çıkardın (ör. "Glass")
}

local Remotes = {}

function Remotes.init()
	local folder = Instance.new("Folder")
	folder.Name = "Remotes"
	for _, name in NAMES do
		local remote = Instance.new("RemoteEvent")
		remote.Name = name
		remote.Parent = folder
	end
	folder.Parent = ReplicatedStorage
end

function Remotes.get(name: string): RemoteEvent
	return ReplicatedStorage:WaitForChild("Remotes"):WaitForChild(name) :: RemoteEvent
end

return Remotes
