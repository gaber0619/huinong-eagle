/**
 * 最简 MQTT Broker（邮局）
 *
 * 这个文件只做三件事：启动 Aedes、监听 1883、打印关键日志。
 * MQTT 协议的细节（拆包、订阅表、QoS、心跳、重连……）全在 Aedes 库里。
 *
 * 启动：cd broker && npm start
 * 改端口：设置环境变量 MQTT_PORT
 */
// 创建邮局对象
const aedes = require("aedes")();
const net = require("net");

const PORT = Number(process.env.MQTT_PORT || 1883);
const server = net.createServer(aedes.handle);

// 监听
server.listen(PORT, () => {
  console.log(`[broker] MQTT 已启动：mqtt://127.0.0.1:${PORT}`);
  console.log("[broker] 按 Ctrl+C 停止");
});

// 有客户端链接
aedes.on("client", (client) => {
  console.log(`[broker] 客户端连接：${client.id}`);
});

// 客户端断开
aedes.on("clientDisconnect", (client) => {
  console.log(`[broker] 客户端断开：${client.id}`);
});

// 收到信息
aedes.on("publish", (packet, client) => {
  if (!client) return; // Broker 自己产生的消息不打印
  console.log(`[broker] ${client.id} -> ${packet.topic}（${packet.payload.length} 字节）`);
});

// 监听 Ctrl+C  按下后执行关闭操作
process.on("SIGINT", () => {
  console.log("\n[broker] 正在关闭…");
  server.close(() => process.exit(0));
});
