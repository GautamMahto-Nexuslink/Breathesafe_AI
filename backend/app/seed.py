"""Idempotent demo data seeding: demo user, household, family, community challenges/events/posts.

Run manually with:  python -m app.seed
"""
import asyncio
import logging
from datetime import date, timedelta

from sqlalchemy import select

from app.database import SessionLocal
from app.models import (AlertSettings, CarpoolGroup, CarpoolMember, Challenge, ChallengeParticipation, CommunityEvent,
                        CommunityPost, EventRSVP, FamilyMember, Household, SustainabilityCommitment, User)
from app.utils.security import hash_password

log = logging.getLogger(__name__)

DEMO_EMAIL = "demo@breathesafe.ai"
DEMO_PASSWORD = "Demo@1234"

NEIGHBOURS = [("Priya Sharma", "Priya S."), ("Arjun Mehta", "Arjun M."), ("Fatima Khan", "Fatima K."),
              ("Vikram Rao", "Vikram R."), ("Neha Gupta", "Neha G."), ("Sameer Joshi", "Sameer J.")]


async def seed() -> None:
    async with SessionLocal() as db:
        if (await db.execute(select(User).where(User.email == DEMO_EMAIL))).scalar_one_or_none():
            return
        today = date.today()
        demo = User(email=DEMO_EMAIL, name="Demo Family", hashed_password=hash_password(DEMO_PASSWORD), is_demo=True,
                    public_alias="Demo Family")
        db.add(demo)
        await db.flush()
        hh = Household(user_id=demo.id, city="New Delhi", latitude=28.6139, longitude=77.2090, timezone="Asia/Kolkata",
                       household_size=4, commute_mode="motorcycle", commute_distance_km=15, commute_days_per_week=5,
                       vehicle_efficiency_km_per_l=45, routine_type="office", work_start="09:30", work_end="18:00",
                       wake_time="06:30", outdoor_activities=["walking", "kids_play"], outdoor_minutes_per_day=60,
                       cooking_fuel="lpg", has_air_purifier=True, purifier_cadr_m3h=250, has_exhaust_fan=True,
                       has_ac=True, has_mech_ventilation=False, has_indoor_plants=True,
                       preferences={"diet": "vegetarian", "budget_conscious": True}, onboarding_completed=True)
        db.add(hh)
        await db.flush()
        db.add_all([
            FamilyMember(household_id=hh.id, name="Asha", age_group="adult", age=38),
            FamilyMember(household_id=hh.id, name="Rohan", age_group="child", age=8, outdoor_activities=["kids_play"]),
            FamilyMember(household_id=hh.id, name="Kamala", age_group="older_adult", age=67, respiratory_sensitive=True,
                         notes="Prefers morning walks"),
            AlertSettings(user_id=demo.id, aqi_threshold=150),
        ])

        neighbours = []
        for name, alias in NEIGHBOURS:
            u = User(email=f"{alias.split()[0].lower()}@example.org", name=name, public_alias=alias,
                     hashed_password=hash_password("NotARealLogin123"), is_demo=True)
            db.add(u)
            neighbours.append(u)
        await db.flush()
        for u in neighbours:
            db.add(Household(user_id=u.id, city="New Delhi", onboarding_completed=True))

        d = lambda n: (today + timedelta(days=n)).isoformat()  # noqa: E731
        challenges = [
            Challenge(title="Car-free Tuesdays", category="transport", action_label="Log a car-free commute day",
                      description="Leave your car or motorcycle at home every Tuesday - take the metro, bus, carpool or work from home.",
                      points_per_action=20, co2_kg_per_action=2.5,
                      methodology="≈ 15 km × 2 trips × 0.085 kg CO2/km (average of petrol car and motorcycle) ≈ 2.5 kg per day.",
                      start_date=d(-10), end_date=d(50)),
            Challenge(title="No-Burn Winter Pledge", category="waste", action_label="Log a week without burning",
                      description="Pledge not to burn leaves, garbage or wood this winter. Report open burning to local authorities.",
                      points_per_action=15, co2_kg_per_action=2.0,
                      methodology="≈ 2.5 kg of waste not burned per week × 0.8 kg fossil CO2/kg ≈ 2 kg (plus ≈ 25 g PM2.5 avoided).",
                      start_date=d(-20), end_date=d(70)),
            Challenge(title="Carpool Week", category="transport", action_label="Log a shared ride",
                      description="Share at least 3 rides this week with neighbours or colleagues.",
                      points_per_action=10, co2_kg_per_action=1.7,
                      methodology="15 km shared by 3 people saves ≈ 2/3 × 15 km × 0.17 kg CO2/km ≈ 1.7 kg per ride.",
                      start_date=d(-2), end_date=d(5)),
            Challenge(title="Switch-off Hour", category="household", action_label="Log an hour of non-essential appliances off",
                      description="Switch off non-essential lights and appliances for an hour each evening.",
                      points_per_action=5, co2_kg_per_action=0.35,
                      methodology="≈ 0.5 kWh saved × 0.71 kg CO2/kWh grid factor ≈ 0.35 kg.",
                      start_date=d(-5), end_date=d(25)),
            Challenge(title="Plant 100 Trees in Lodhi Colony", category="community", action_label="Log a tree planted",
                      description="Join neighbourhood tree-planting drives. Trees provide shade and habitat; their effect on "
                                  "local PM2.5 is small and long-term.",
                      points_per_action=25, co2_kg_per_action=0.0,
                      methodology="CO2 uptake from saplings is small in the first years, so we count 0 kg per action. "
                                  "Participation is what's tracked.",
                      start_date=d(3), end_date=d(40)),
        ]
        db.add_all(challenges)
        await db.flush()
        pts = [(0, 12), (1, 8), (2, 5), (0, 6), (3, 14), (1, 4)]
        for u, (ci, acts) in zip(neighbours, pts):
            c = challenges[ci]
            db.add(ChallengeParticipation(user_id=u.id, challenge_id=c.id, actions_count=acts, points=acts * c.points_per_action))
            db.add(SustainabilityCommitment(user_id=u.id, key="transit_switch", title="Public transport instead of your own vehicle",
                                            monthly_co2_kg=round(12 + acts * 1.5, 1), monthly_savings=900 + acts * 40,
                                            monthly_vehicle_km_avoided=150 + acts * 5))
        db.add(ChallengeParticipation(user_id=demo.id, challenge_id=challenges[1].id, actions_count=3,
                                      points=3 * challenges[1].points_per_action))

        db.add_all([
            CommunityPost(user_id=neighbours[0].id, city="New Delhi", category="indoor",
                          content="Built a DIY box-fan filter with 4 MERV-13 filters for our kids' room. Cheap and the cheap PM monitor shows a big drop!"),
            CommunityPost(user_id=neighbours[2].id, city="New Delhi", category="transport",
                          content="The Violet Line metro is much less smoky than my old scooter commute. 25 min door to door."),
            CommunityPost(user_id=neighbours[4].id, city="New Delhi", category="waste",
                          content="Our RWA started collecting dry leaves for composting instead of burning them. Ask your society to do the same!"),
        ])
        g1 = CarpoolGroup(created_by=neighbours[1].id, city="New Delhi", from_area="Lajpat Nagar", to_area="Connaught Place",
                          departure_time="08:45", seats=3)
        g2 = CarpoolGroup(created_by=neighbours[3].id, city="New Delhi", from_area="Dwarka Sector 10", to_area="Gurugram Cyber City",
                          departure_time="08:15", seats=4)
        db.add_all([g1, g2])
        await db.flush()
        db.add_all([CarpoolMember(user_id=neighbours[1].id, group_id=g1.id), CarpoolMember(user_id=neighbours[3].id, group_id=g2.id),
                    CarpoolMember(user_id=neighbours[5].id, group_id=g2.id)])
        e1 = CommunityEvent(title="Neem & Peepal planting drive", type="tree_planting", city="New Delhi",
                            description="Bring gloves and a water bottle. Saplings provided by the RWA. Wear an N95 if AQI is high.",
                            date=d(6), time="10:00", area="Lodhi Garden (Gate 1)", created_by=neighbours[4].id)
        e2 = CommunityEvent(title="Clean-air awareness walk (indoors if AQI > 200)", type="awareness", city="New Delhi",
                            description="Short talk on purifiers, masks and avoiding waste burning, followed by Q&A.",
                            date=d(10), time="11:00", area="Community Centre, Defence Colony", created_by=neighbours[0].id)
        db.add_all([e1, e2])
        await db.flush()
        db.add_all([EventRSVP(user_id=neighbours[4].id, event_id=e1.id), EventRSVP(user_id=neighbours[2].id, event_id=e1.id),
                    EventRSVP(user_id=neighbours[0].id, event_id=e2.id)])
        await db.commit()
        log.info("Seeded demo data (demo user %s)", DEMO_EMAIL)


if __name__ == "__main__":
    logging.basicConfig(level="INFO")
    asyncio.run(seed())
