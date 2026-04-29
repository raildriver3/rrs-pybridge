//------------------------------------------------------------------------------
//
//      Python bridge plugin for RRS
//
//------------------------------------------------------------------------------
#include    "pybridge.h"

#include    <CfgReader.h>
#include    <Journal.h>

#include    <QByteArray>
#include    <QDateTime>
#include    <QDir>
#include    <QJsonArray>
#include    <QJsonDocument>
#include    <QJsonObject>
#include    <QJsonValue>
#include    <QTcpServer>
#include    <QTcpSocket>
#include    <QUdpSocket>

//------------------------------------------------------------------------------
//
//------------------------------------------------------------------------------
PyBridge::PyBridge(QObject *parent)
    : VirtualInterfaceDevice(parent)
{
    cfg_dir = "pybridge";
}

//------------------------------------------------------------------------------
//
//------------------------------------------------------------------------------
PyBridge::~PyBridge()
{
    for (auto *c : qAsConst(tcp_clients))
    {
        c->disconnectFromHost();
        c->deleteLater();
    }
    tcp_clients.clear();

    if (tcp_server != nullptr)
    {
        tcp_server->close();
        tcp_server->deleteLater();
        tcp_server = nullptr;
    }

    if (udp != nullptr)
    {
        udp->close();
        udp->deleteLater();
        udp = nullptr;
    }
}

//------------------------------------------------------------------------------
//
//------------------------------------------------------------------------------
bool PyBridge::init(QString cfg_path)
{
    if (!load_config(cfg_path + QDir::separator() + "pybridge.xml"))
    {
        Journal::instance()->error("PyBridge: config not found at " + cfg_path);
        return false;
    }

    udp = new QUdpSocket(this);
    if (!udp->bind(QHostAddress::AnyIPv4, 0, QUdpSocket::ShareAddress))
    {
        Journal::instance()->error("PyBridge: failed to bind UDP sender socket: "
                                   + udp->errorString());
        return false;
    }
    Journal::instance()->info(QString("PyBridge: UDP feedback -> %1:%2")
                              .arg(udp_target_host.toString())
                              .arg(udp_target_port));

    tcp_server = new QTcpServer(this);
    connect(tcp_server, &QTcpServer::newConnection,
            this, &PyBridge::onNewTcpConnection);

    if (!tcp_server->listen(tcp_listen_host, tcp_listen_port))
    {
        Journal::instance()->error("PyBridge: failed to listen on TCP "
                                   + tcp_listen_host.toString()
                                   + ":" + QString::number(tcp_listen_port)
                                   + " - " + tcp_server->errorString());
        return false;
    }
    Journal::instance()->info(QString("PyBridge: TCP control listening on %1:%2")
                              .arg(tcp_server->serverAddress().toString())
                              .arg(tcp_server->serverPort()));

    return true;
}

//------------------------------------------------------------------------------
//
//------------------------------------------------------------------------------
void PyBridge::process()
{
    if (udp != nullptr && udp_target_port != 0)
    {
        const QByteArray packet = buildFeedbackPacket();
        udp->writeDatagram(packet, udp_target_host, udp_target_port);

        for (auto *c : qAsConst(tcp_clients))
        {
            if (c->state() == QAbstractSocket::ConnectedState)
            {
                c->write(packet);
                c->write("\n");
            }
        }
    }

    emit sendControlSignals(control_signals);
}

//------------------------------------------------------------------------------
//
//------------------------------------------------------------------------------
void PyBridge::onNewTcpConnection()
{
    while (tcp_server->hasPendingConnections())
    {
        QTcpSocket *client = tcp_server->nextPendingConnection();
        connect(client, &QTcpSocket::readyRead,
                this, &PyBridge::onTcpReadyRead);
        connect(client, &QTcpSocket::disconnected,
                this, &PyBridge::onTcpClientDisconnected);
        tcp_clients.append(client);

        Journal::instance()->info("PyBridge: TCP client connected from "
                                  + client->peerAddress().toString()
                                  + ":" + QString::number(client->peerPort()));
    }
}

//------------------------------------------------------------------------------
//
//------------------------------------------------------------------------------
void PyBridge::onTcpClientDisconnected()
{
    auto *client = qobject_cast<QTcpSocket*>(sender());
    if (client == nullptr)
        return;

    tcp_clients.removeAll(client);
    Journal::instance()->info("PyBridge: TCP client disconnected");
    client->deleteLater();
}

//------------------------------------------------------------------------------
//
//------------------------------------------------------------------------------
void PyBridge::onTcpReadyRead()
{
    auto *client = qobject_cast<QTcpSocket*>(sender());
    if (client == nullptr)
        return;

    while (client->canReadLine())
    {
        QByteArray line = client->readLine().trimmed();
        if (line.isEmpty())
            continue;

        applyControlPayload(line, client);
    }
}

//------------------------------------------------------------------------------
//
//------------------------------------------------------------------------------
QByteArray PyBridge::buildFeedbackPacket() const
{
    QJsonObject root;
    root["t"] = QJsonValue::fromVariant(QDateTime::currentMSecsSinceEpoch());

    QJsonArray active;
    if (send_full_array)
    {
        QJsonArray values;
        for (size_t i = 0; i < feedback_signals_t::MAX_FEEDBACK_SIGNALS; ++i)
        {
            const auto &s = feedback_signals.analogSignal[i];
            values.append(static_cast<double>(s.cur_value));
            if (s.is_active)
                active.append(static_cast<int>(i));
        }
        root["values"] = values;
    }
    else
    {
        QJsonObject values;
        for (size_t i = 0; i < feedback_signals_t::MAX_FEEDBACK_SIGNALS; ++i)
        {
            const auto &s = feedback_signals.analogSignal[i];
            if (send_only_active && !s.is_active)
                continue;
            values[QString::number(i)] = static_cast<double>(s.cur_value);
            if (s.is_active)
                active.append(static_cast<int>(i));
        }
        root["values"] = values;
    }

    root["active"] = active;
    root["count"] = static_cast<int>(feedback_signals_t::MAX_FEEDBACK_SIGNALS);

    return QJsonDocument(root).toJson(QJsonDocument::Compact);
}

//------------------------------------------------------------------------------
//
//------------------------------------------------------------------------------
void PyBridge::applyControlPayload(const QByteArray &payload, QTcpSocket *origin)
{
    QJsonParseError err;
    const QJsonDocument doc = QJsonDocument::fromJson(payload, &err);
    if (err.error != QJsonParseError::NoError || !doc.isObject())
    {
        Journal::instance()->warning("PyBridge: malformed control payload: "
                                     + err.errorString());
        if (origin != nullptr)
            origin->write("{\"error\":\"bad json\"}\n");
        return;
    }

    const QJsonObject root = doc.object();
    const QJsonValue ctrl = root.value("control");
    if (!ctrl.isObject())
    {
        if (origin != nullptr)
            origin->write("{\"error\":\"missing 'control' object\"}\n");
        return;
    }

    const QJsonObject ctrl_obj = ctrl.toObject();
    int updated = 0;
    for (auto it = ctrl_obj.constBegin(); it != ctrl_obj.constEnd(); ++it)
    {
        bool ok = false;
        const int idx = it.key().toInt(&ok);
        if (!ok || idx < 0
            || idx >= static_cast<int>(control_signals_t::MAX_CONTROL_SIGNALS))
            continue;

        const float value = static_cast<float>(it.value().toDouble());
        control_signals.analogSignal[idx].is_active = true;
        control_signals.analogSignal[idx].setValue(value);
        ++updated;
    }

    if (origin != nullptr)
    {
        QByteArray ack = "{\"ack\":" + QByteArray::number(updated) + "}\n";
        origin->write(ack);
    }
}

//------------------------------------------------------------------------------
//
//------------------------------------------------------------------------------
bool PyBridge::load_config(QString path)
{
    CfgReader cfg;
    if (!cfg.load(path))
        return false;

    QString udp_host_s = "127.0.0.1";
    int     udp_port_i = 54321;
    QString tcp_host_s = "127.0.0.1";
    int     tcp_port_i = 54322;

    cfg.getString("Network", "UdpHost", udp_host_s);
    cfg.getInt   ("Network", "UdpPort", udp_port_i);
    cfg.getString("Network", "TcpHost", tcp_host_s);
    cfg.getInt   ("Network", "TcpPort", tcp_port_i);

    bool only_active = false;
    bool full_array = true;
    cfg.getBool("Feedback", "OnlyActive", only_active);
    cfg.getBool("Feedback", "FullArray",  full_array);

    udp_target_host  = QHostAddress(udp_host_s);
    udp_target_port  = static_cast<quint16>(udp_port_i);
    tcp_listen_host  = QHostAddress(tcp_host_s);
    tcp_listen_port  = static_cast<quint16>(tcp_port_i);
    send_only_active = only_active;
    send_full_array  = full_array;

    return true;
}

//------------------------------------------------------------------------------
//
//------------------------------------------------------------------------------
GET_INTERFACE_DEVICE(PyBridge)
