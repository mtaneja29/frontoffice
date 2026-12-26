"""Project how a team's 240 minutes are shared, before or after a trade."""

import numpy as np

TEAM_MINUTES = 240
MAX_MINUTES = 38
MAX_INCREASE = 4


def project_minutes(recent_minutes: np.ndarray, availability: np.ndarray) -> np.ndarray:
    """Scale everyone's usual minutes by the same factor until the team's add up to 240.

    Nobody goes more than four minutes above his recent average, or above 38 unless he is
    there already. What capped players cannot take is shared among the rest. If everyone is
    capped, the result adds up to less than 240 and replacement players cover the gap.
    """
    usual = recent_minutes * availability
    most = np.minimum(recent_minutes + MAX_INCREASE, MAX_MINUTES) * availability
    most = np.maximum(most, usual)
    minutes = np.zeros(len(usual))
    # Players who did not play lately would never reach a cap, so they get no minutes.
    open_to_more = usual > 0
    while open_to_more.any():
        left = TEAM_MINUTES - minutes[~open_to_more].sum()
        minutes[open_to_more] = usual[open_to_more] * left / usual[open_to_more].sum()
        over = open_to_more & (minutes > most)
        if not over.any():
            break
        minutes[over] = most[over]
        open_to_more &= ~over
    return minutes
