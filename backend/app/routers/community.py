from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import (CarpoolGroup, CarpoolMember, Challenge, ChallengeParticipation, CommunityEvent, CommunityPost,
                        EventRSVP, Household, PostLike, User)
from app.routers.sustainability import community_totals
from app.schemas.recommendation import CarpoolIn, ChallengeProgress, EventIn, JoinChallenge, PostIn
from app.services import air_quality_service as aqs
from app.services.context import user_location
from app.utils.security import get_current_user

router = APIRouter(prefix="/api/community", tags=["Community"])


def alias(u: User) -> str:
    """Public display name - never email or location."""
    if u.public_alias:
        return u.public_alias
    parts = u.name.split()
    return f"{parts[0]} {parts[-1][0]}." if len(parts) > 1 else parts[0]


async def _challenges(db: AsyncSession, user: User) -> list[dict]:
    rows = (await db.execute(select(Challenge).order_by(Challenge.start_date))).scalars().all()
    counts = dict((await db.execute(select(ChallengeParticipation.challenge_id, func.count())
                                    .group_by(ChallengeParticipation.challenge_id))).all())
    actions = dict((await db.execute(select(ChallengeParticipation.challenge_id, func.sum(ChallengeParticipation.actions_count))
                                     .group_by(ChallengeParticipation.challenge_id))).all())
    mine = {p.challenge_id: p for p in (await db.execute(select(ChallengeParticipation).where(
        ChallengeParticipation.user_id == user.id))).scalars()}
    today = date.today().isoformat()
    out = []
    for c in rows:
        p = mine.get(c.id)
        total_actions = int(actions.get(c.id) or 0)
        out.append({"id": c.id, "title": c.title, "description": c.description, "category": c.category,
                    "action_label": c.action_label, "points_per_action": c.points_per_action,
                    "co2_kg_per_action": c.co2_kg_per_action, "methodology": c.methodology,
                    "start_date": c.start_date, "end_date": c.end_date,
                    "status": "upcoming" if c.start_date > today else "ended" if c.end_date < today else "active",
                    "participants": int(counts.get(c.id, 0)), "total_actions": total_actions,
                    "estimated_co2_kg": round(total_actions * c.co2_kg_per_action, 1),
                    "joined": p is not None, "my_actions": p.actions_count if p else 0, "my_points": p.points if p else 0})
    return out


@router.get("")
async def overview(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    loc, tz = user_location(user)
    bundle = await aqs.get_bundle(loc["latitude"], loc["longitude"], tz)
    hist = aqs.build_history(bundle, 7)

    lb_rows = (await db.execute(select(User, func.sum(ChallengeParticipation.points).label("pts"),
                                       func.sum(ChallengeParticipation.actions_count).label("acts"))
                                .join(ChallengeParticipation, ChallengeParticipation.user_id == User.id)
                                .group_by(User.id).order_by(func.sum(ChallengeParticipation.points).desc()).limit(10))).all()
    leaderboard = [{"rank": i + 1, "name": alias(u), "points": int(pts or 0), "actions": int(acts or 0),
                    "is_you": u.id == user.id} for i, (u, pts, acts) in enumerate(lb_rows)]

    posts = (await db.execute(select(CommunityPost, User).join(User, User.id == CommunityPost.user_id)
                              .order_by(CommunityPost.created_at.desc()).limit(20))).all()
    liked = {r for (r,) in (await db.execute(select(PostLike.post_id).where(PostLike.user_id == user.id))).all()}

    carpools = (await db.execute(select(CarpoolGroup).order_by(CarpoolGroup.departure_time))).scalars().all()
    cp_counts = dict((await db.execute(select(CarpoolMember.group_id, func.count()).group_by(CarpoolMember.group_id))).all())
    my_cp = {r for (r,) in (await db.execute(select(CarpoolMember.group_id).where(CarpoolMember.user_id == user.id))).all()}

    events = (await db.execute(select(CommunityEvent).where(CommunityEvent.date >= date.today().isoformat())
                               .order_by(CommunityEvent.date))).scalars().all()
    ev_counts = dict((await db.execute(select(EventRSVP.event_id, func.count()).group_by(EventRSVP.event_id))).all())
    my_ev = {r for (r,) in (await db.execute(select(EventRSVP.event_id).where(EventRSVP.user_id == user.id))).all()}

    challenges = await _challenges(db, user)
    commit_totals = await community_totals(db)
    challenge_co2 = sum(c["estimated_co2_kg"] for c in challenges)
    members = (await db.execute(select(func.count(User.id)))).scalar_one()
    participants = (await db.execute(select(func.count(func.distinct(ChallengeParticipation.user_id))))).scalar_one()

    return {
        "city": loc["name"],
        "air_quality_trend": {"daily": hist["daily"], "source": hist["source"]},
        "stats": {
            "impact_type": "community_emissions",
            "members": int(members), "challenge_participants": int(participants),
            "committed_households": commit_totals["households"],
            "monthly_co2_kg_from_commitments": commit_totals["monthly_co2_kg"],
            "monthly_vehicle_km_avoided": commit_totals["monthly_vehicle_km_avoided"],
            "co2_kg_from_challenge_actions": round(challenge_co2, 1),
            "note": "Community totals are estimates of emissions avoided, summed from members' commitments and logged "
                    "actions. They are not measured changes in local AQI.",
        },
        "leaderboard": leaderboard,
        "leaderboard_note": "Ranks participation (points for logged actions) - never health outcomes. Only public aliases shown.",
        "challenges": challenges,
        "posts": [{"id": p.id, "author": alias(u), "category": p.category, "content": p.content, "likes": p.likes,
                   "liked": p.id in liked, "is_mine": p.user_id == user.id, "created_at": p.created_at.isoformat()}
                  for p, u in posts],
        "carpools": [{"id": c.id, "from_area": c.from_area, "to_area": c.to_area, "departure_time": c.departure_time,
                      "seats": c.seats, "members": int(cp_counts.get(c.id, 0)), "joined": c.id in my_cp,
                      "is_mine": c.created_by == user.id} for c in carpools],
        "events": [{"id": e.id, "title": e.title, "type": e.type, "description": e.description, "date": e.date,
                    "time": e.time, "area": e.area, "attendees": int(ev_counts.get(e.id, 0)), "going": e.id in my_ev}
                   for e in events],
        "privacy": "Only neighbourhood-level areas and public aliases are shown. Exact household locations are never published.",
    }


@router.get("/challenges")
async def list_challenges(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return {"challenges": await _challenges(db, user)}


@router.post("/challenges/join")
async def join_challenge(body: JoinChallenge, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if await db.get(Challenge, body.challenge_id) is None:
        raise HTTPException(404, "Challenge not found")
    db.add(ChallengeParticipation(user_id=user.id, challenge_id=body.challenge_id))
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        return {"detail": "Already joined"}
    return {"detail": "Joined challenge"}


@router.post("/challenges/{challenge_id}/leave")
async def leave_challenge(challenge_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    p = (await db.execute(select(ChallengeParticipation).where(ChallengeParticipation.user_id == user.id,
                                                               ChallengeParticipation.challenge_id == challenge_id))).scalar_one_or_none()
    if p:
        await db.delete(p)
        await db.commit()
    return {"detail": "Left challenge"}


@router.post("/challenges/{challenge_id}/progress")
async def log_progress(challenge_id: int, body: ChallengeProgress, user: User = Depends(get_current_user),
                       db: AsyncSession = Depends(get_db)):
    c = await db.get(Challenge, challenge_id)
    p = (await db.execute(select(ChallengeParticipation).where(ChallengeParticipation.user_id == user.id,
                                                               ChallengeParticipation.challenge_id == challenge_id))).scalar_one_or_none()
    if c is None or p is None:
        raise HTTPException(404, "Join the challenge first")
    p.actions_count += body.actions
    p.points += body.actions * c.points_per_action
    await db.commit()
    return {"my_actions": p.actions_count, "my_points": p.points,
            "estimated_co2_kg": round(p.actions_count * c.co2_kg_per_action, 1)}


@router.post("/posts", status_code=201)
async def create_post(body: PostIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    p = CommunityPost(user_id=user.id, content=body.content, category=body.category,
                      city=user.household.city if user.household else None)
    db.add(p)
    await db.commit()
    return {"id": p.id}


@router.delete("/posts/{post_id}")
async def delete_post(post_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    p = (await db.execute(select(CommunityPost).where(CommunityPost.id == post_id,
                                                      CommunityPost.user_id == user.id))).scalar_one_or_none()
    if p is None:
        raise HTTPException(404, "Post not found")
    await db.delete(p)
    await db.commit()
    return {"detail": "Deleted"}


@router.post("/posts/{post_id}/like")
async def like_post(post_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    p = await db.get(CommunityPost, post_id)
    if p is None:
        raise HTTPException(404, "Post not found")
    existing = (await db.execute(select(PostLike).where(PostLike.user_id == user.id, PostLike.post_id == post_id))).scalar_one_or_none()
    if existing:
        await db.delete(existing)
        p.likes = max(0, p.likes - 1)
        liked = False
    else:
        db.add(PostLike(user_id=user.id, post_id=post_id))
        p.likes += 1
        liked = True
    await db.commit()
    return {"likes": p.likes, "liked": liked}


@router.post("/carpools", status_code=201)
async def create_carpool(body: CarpoolIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    g = CarpoolGroup(created_by=user.id, city=user.household.city if user.household else None, **body.model_dump())
    db.add(g)
    await db.flush()
    db.add(CarpoolMember(user_id=user.id, group_id=g.id))
    await db.commit()
    return {"id": g.id}


@router.post("/carpools/{group_id}/join")
async def join_carpool(group_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    g = await db.get(CarpoolGroup, group_id)
    if g is None:
        raise HTTPException(404, "Carpool not found")
    existing = (await db.execute(select(CarpoolMember).where(CarpoolMember.user_id == user.id,
                                                             CarpoolMember.group_id == group_id))).scalar_one_or_none()
    if existing:
        await db.delete(existing)
        await db.commit()
        return {"joined": False}
    count = (await db.execute(select(func.count()).where(CarpoolMember.group_id == group_id))).scalar_one()
    if count >= g.seats + 1:
        raise HTTPException(400, "This carpool is full")
    db.add(CarpoolMember(user_id=user.id, group_id=group_id))
    await db.commit()
    return {"joined": True}


@router.post("/events", status_code=201)
async def create_event(body: EventIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if body.date < date.today().isoformat():
        raise HTTPException(422, "Event date must be today or later")
    e = CommunityEvent(created_by=user.id, city=user.household.city if user.household else None, **body.model_dump())
    db.add(e)
    await db.flush()
    db.add(EventRSVP(user_id=user.id, event_id=e.id))
    await db.commit()
    return {"id": e.id}


@router.post("/events/{event_id}/rsvp")
async def rsvp(event_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if await db.get(CommunityEvent, event_id) is None:
        raise HTTPException(404, "Event not found")
    existing = (await db.execute(select(EventRSVP).where(EventRSVP.user_id == user.id,
                                                         EventRSVP.event_id == event_id))).scalar_one_or_none()
    if existing:
        await db.delete(existing)
        await db.commit()
        return {"going": False}
    db.add(EventRSVP(user_id=user.id, event_id=event_id))
    await db.commit()
    return {"going": True}


__all__ = ["router", "Household"]
