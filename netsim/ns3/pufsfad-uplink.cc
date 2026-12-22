// Uplink delivery in a single-gateway LoRaWAN cell, used to cross-check the protocol simulator
// (code/analysis/lorasim.py). Devices are placed uniformly in a disc, use the smallest spreading
// factor the gateway can receive, and send one unconfirmed frame per period.
// Output (one line): nDevices radius shadowing seed sent received n_sf7 .. n_sf12 n_out
#include "ns3/core-module.h"
#include "ns3/lorawan-module.h"
#include "ns3/mobility-helper.h"
#include "ns3/point-to-point-helper.h"

using namespace ns3;
using namespace lorawan;

int
main(int argc, char* argv[])
{
    int nDevices = 1000, payload = 20, seed = 1;
    double radius = 5000, period = 600, sim = 1800;
    bool shadowing = false;
    CommandLine cmd(__FILE__);
    cmd.AddValue("nDevices", "end devices", nDevices);
    cmd.AddValue("radius", "disc radius (m)", radius);
    cmd.AddValue("period", "inter-transmission time (s)", period);
    cmd.AddValue("sim", "simulated time (s)", sim);
    cmd.AddValue("payload", "application payload (bytes)", payload);
    cmd.AddValue("shadowing", "correlated log-normal shadowing", shadowing);
    cmd.AddValue("seed", "RNG run", seed);
    cmd.Parse(argc, argv);
    RngSeedManager::SetSeed(12345);
    RngSeedManager::SetRun(seed);

    MobilityHelper mobility;
    mobility.SetPositionAllocator("ns3::UniformDiscPositionAllocator", "rho", DoubleValue(radius),
                                  "X", DoubleValue(0.0), "Y", DoubleValue(0.0));
    mobility.SetMobilityModel("ns3::ConstantPositionMobilityModel");

    Ptr<LogDistancePropagationLossModel> loss = CreateObject<LogDistancePropagationLossModel>();
    loss->SetPathLossExponent(3.76);
    loss->SetReference(1, 7.7);
    if (shadowing)
    {
        loss->SetNext(CreateObject<CorrelatedShadowingPropagationLossModel>());
    }
    Ptr<LoraChannel> channel =
        CreateObject<LoraChannel>(loss, CreateObject<ConstantSpeedPropagationDelayModel>());

    LoraPhyHelper phyHelper;
    phyHelper.SetChannel(channel);
    LorawanMacHelper macHelper;
    LoraHelper helper;
    helper.EnablePacketTracking();

    NodeContainer endDevices;
    endDevices.Create(nDevices);
    mobility.Install(endDevices);
    for (auto j = endDevices.Begin(); j != endDevices.End(); ++j)
    {
        Ptr<MobilityModel> m = (*j)->GetObject<MobilityModel>();
        Vector p = m->GetPosition();
        p.z = 1.2;
        m->SetPosition(p);
    }
    macHelper.SetAddressGenerator(CreateObject<LoraDeviceAddressGenerator>(54, 1864));
    phyHelper.SetDeviceType(LoraPhyHelper::ED);
    macHelper.SetDeviceType(LorawanMacHelper::ED_A);
    helper.Install(phyHelper, macHelper, endDevices);

    NodeContainer gateways;
    gateways.Create(1);
    Ptr<ListPositionAllocator> allocator = CreateObject<ListPositionAllocator>();
    allocator->Add(Vector(0.0, 0.0, 15.0));
    mobility.SetPositionAllocator(allocator);
    mobility.Install(gateways);
    phyHelper.SetDeviceType(LoraPhyHelper::GW);
    macHelper.SetDeviceType(LorawanMacHelper::GW);
    helper.Install(phyHelper, macHelper, gateways);

    std::vector<int> sf = LorawanMacHelper::SetSpreadingFactorsUp(endDevices, gateways, channel);

    PeriodicSenderHelper appHelper;
    appHelper.SetPeriod(Seconds(period));
    appHelper.SetPacketSize(payload);
    ApplicationContainer apps = appHelper.Install(endDevices);
    apps.Start(Time(0));
    apps.Stop(Seconds(sim));

    Ptr<Node> server = CreateObject<Node>();
    PointToPointHelper p2p;
    p2p.SetDeviceAttribute("DataRate", StringValue("5Mbps"));
    p2p.SetChannelAttribute("Delay", StringValue("2ms"));
    P2PGwRegistration_t reg;
    for (auto gw = gateways.Begin(); gw != gateways.End(); ++gw)
    {
        auto c = p2p.Install(server, *gw);
        reg.emplace_back(DynamicCast<PointToPointNetDevice>(c.Get(0)), *gw);
    }
    NetworkServerHelper nsHelper;
    nsHelper.SetGatewaysP2P(reg);
    nsHelper.SetEndDevices(endDevices);
    nsHelper.Install(server);
    ForwarderHelper().Install(gateways);

    Simulator::Stop(Seconds(sim) + Minutes(10));
    Simulator::Run();
    Simulator::Destroy();

    LoraPacketTracker& tracker = helper.GetPacketTracker();
    std::cout << nDevices << " " << radius << " " << shadowing << " " << seed << " "
              << tracker.CountMacPacketsGlobally(Time(0), Seconds(sim) + Minutes(10));
    for (int c : sf)
    {
        std::cout << " " << c;
    }
    std::cout << std::endl;
    return 0;
}
