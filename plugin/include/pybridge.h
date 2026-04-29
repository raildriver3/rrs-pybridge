//------------------------------------------------------------------------------
//
//      Python bridge plugin for RRS
//
//      Streams the full feedback_signals_t array over UDP and accepts
//      control_signals_t updates over TCP, so external tooling written in
//      any language (Python, C#, Lua...) can read locomotive state and
//      drive the cabin without linking against Qt.
//
//      Outgoing UDP frames are JSON, one datagram per process() tick:
//          {"t": <ms>, "active": [...indices...], "values":[...1000 floats...]}
//
//      Incoming TCP messages are newline-delimited JSON:
//          {"control": {"<index>": <value>, ...}}
//
//      Configuration: cfg/devices/pybridge/pybridge.xml
//
//------------------------------------------------------------------------------
#ifndef     PYBRIDGE_H
#define     PYBRIDGE_H

#include    <QHostAddress>
#include    <QObject>

#include    "virtual-interface-device.h"

class QUdpSocket;
class QTcpServer;
class QTcpSocket;

//------------------------------------------------------------------------------
//
//------------------------------------------------------------------------------
class PyBridge : public VirtualInterfaceDevice
{
    Q_OBJECT

public:

    explicit PyBridge(QObject *parent = nullptr);

    ~PyBridge() override;

    bool init(QString cfg_path) override;

    void process() override;

private slots:

    void onNewTcpConnection();

    void onTcpClientDisconnected();

    void onTcpReadyRead();

private:

    QUdpSocket  *udp = nullptr;

    QTcpServer  *tcp_server = nullptr;

    QList<QTcpSocket*>  tcp_clients;

    QHostAddress    udp_target_host;

    quint16     udp_target_port = 0;

    QHostAddress    tcp_listen_host;

    quint16     tcp_listen_port = 0;

    bool        send_only_active = false;

    bool        send_full_array = true;

    bool        load_config(QString path);

    QByteArray  buildFeedbackPacket() const;

    void        applyControlPayload(const QByteArray &payload, QTcpSocket *origin);
};

#endif // PYBRIDGE_H
