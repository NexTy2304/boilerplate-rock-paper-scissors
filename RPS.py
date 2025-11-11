"""Adaptive Rock, Paper, Scissors player."""

from collections import defaultdict

MOVES = ("R", "P", "S")
BEATS = {'R': 'P', 'P': 'S', 'S': 'R'}
LOSES = {v: k for k, v in BEATS.items()}
QUINCY_PATTERN = ("R", "P", "P", "S", "R")
FALLBACK_SEQUENCE = ("R", "P", "S")
BOT_NAMES = ("quincy", "kris", "mrugesh", "abbey")


def player(prev_play, opponent_history=[], state={"initialized": False}):
    if prev_play == "" or not state.get("initialized"):
        opponent_history.clear()
        _initialize_state(state)

    if prev_play in MOVES:
        opponent_history.append(prev_play)
        state["opponent_counts"][prev_play] += 1
        _update_sequence_counts(state, opponent_history)
        _apply_prediction_results(state, prev_play)

    predictions = _compute_bot_predictions(state)
    move = _choose_move(predictions, state, opponent_history)
    _record_my_move(state, move)
    state["pending_predictions"] = dict(predictions)
    return move


def _initialize_state(state):
    state.clear()
    state["initialized"] = True
    state["my_history"] = []
    state["pending_predictions"] = {}
    state["bot_tracker"] = {
        bot: {"matches": 0, "total": 0}
        for bot in BOT_NAMES
    }
    state["mrugesh_view"] = ['']
    state["abbey_view"] = ['R']
    state["abbey_play_order"] = {a + b: 0 for a in MOVES for b in MOVES}
    state["sequence_counts"] = {
        n: defaultdict(_empty_counter)
        for n in range(1, 4)
    }
    state["opponent_counts"] = {move: 0 for move in MOVES}
    state["fallback_index"] = 0


def _empty_counter():
    return {'R': 0, 'P': 0, 'S': 0}


def _update_sequence_counts(state, opponent_history):
    seq_counts = state["sequence_counts"]
    if not opponent_history:
        return
    latest = opponent_history[-1]
    for length in range(1, 4):
        if len(opponent_history) > length:
            key = "".join(opponent_history[-(length + 1):-1])
            seq_counts[length][key][latest] += 1


def _apply_prediction_results(state, actual_move):
    pending = state.get("pending_predictions", {})
    tracker = state["bot_tracker"]
    for bot, predicted in pending.items():
        if predicted not in MOVES:
            continue
        stats = tracker[bot]
        stats["total"] += 1
        if predicted == actual_move:
            stats["matches"] += 1
    state["pending_predictions"] = {}


def _compute_bot_predictions(state):
    my_history = state["my_history"]
    round_index = len(my_history)
    return {
        "quincy": QUINCY_PATTERN[round_index % len(QUINCY_PATTERN)],
        "kris": _predict_kris(my_history),
        "mrugesh": _predict_mrugesh(state["mrugesh_view"]),
        "abbey": _predict_abbey(state["abbey_view"], state["abbey_play_order"]),
    }


def _predict_kris(my_history):
    if not my_history:
        return 'P'
    return BEATS[my_history[-1]]


def _predict_mrugesh(view):
    last_ten = view[-10:]
    most_common = max(set(last_ten), key=last_ten.count)
    if most_common == '':
        most_common = 'S'
    return BEATS[most_common]


def _predict_abbey(view, play_order):
    last_move = view[-1]
    potential = [last_move + move for move in MOVES]
    counts = {pair: play_order[pair] for pair in potential}
    prediction_pair = max(counts, key=counts.get)
    predicted_player_move = prediction_pair[-1]
    return BEATS[predicted_player_move]


def _choose_move(predictions, state, opponent_history):
    target = _identify_bot(state)
    if target and predictions.get(target) in MOVES:
        return _counter_move(predictions[target])

    move_scores = {move: 0 for move in MOVES}
    tracker = state["bot_tracker"]
    for bot, predicted in predictions.items():
        if predicted not in MOVES:
            continue
        move_scores[predicted] += _bot_weight(tracker[bot])

    for predicted, weight in _extra_predictions(state, opponent_history):
        if predicted in MOVES:
            move_scores[predicted] += weight

    best_prediction = max(move_scores, key=move_scores.get)
    if move_scores[best_prediction] == 0:
        return _fallback_move(state)
    return _counter_move(best_prediction)


def _identify_bot(state):
    tracker = state["bot_tracker"]
    for bot, stats in tracker.items():
        if stats["total"] >= 4 and stats["matches"] == stats["total"]:
            return bot

    best_bot = None
    best_conf = 0
    for bot, stats in tracker.items():
        total = stats["total"]
        if total < 6:
            continue
        confidence = stats["matches"] / total
        if confidence > best_conf:
            best_conf = confidence
            best_bot = bot

    if best_bot and (best_conf >= 0.9 or (best_conf >= 0.8 and tracker[best_bot]["total"] >= 15)):
        return best_bot
    return None


def _bot_weight(stats):
    total = stats["total"]
    matches = stats["matches"]
    if total == 0:
        return 0.5
    accuracy = matches / total
    volume_bonus = min(total, 12) * 0.05
    return 0.2 + accuracy * 0.8 + volume_bonus


def _extra_predictions(state, opponent_history):
    extras = []
    seq_move = _sequence_prediction(state, opponent_history)
    if seq_move:
        extras.append((seq_move, 1.1))

    freq_move = _frequency_prediction(state)
    if freq_move:
        extras.append((freq_move, 0.6))

    if opponent_history:
        extras.append((opponent_history[-1], 0.3))

    return extras


def _sequence_prediction(state, opponent_history):
    seq_counts = state["sequence_counts"]
    for length in range(3, 0, -1):
        if len(opponent_history) >= length:
            key = "".join(opponent_history[-length:])
            counts = seq_counts[length].get(key)
            if counts:
                best_move = max(MOVES, key=lambda mv: counts.get(mv, 0))
                if counts.get(best_move, 0) > 0:
                    return best_move
    return None


def _frequency_prediction(state):
    counts = state["opponent_counts"]
    total = sum(counts.values())
    if total == 0:
        return None
    return max(MOVES, key=lambda mv: counts[mv])


def _fallback_move(state):
    move = FALLBACK_SEQUENCE[state["fallback_index"] % len(FALLBACK_SEQUENCE)]
    state["fallback_index"] = (state["fallback_index"] + 1) % len(FALLBACK_SEQUENCE)
    return move


def _counter_move(predicted):
    return BEATS.get(predicted, 'R')


def _record_my_move(state, move):
    state["my_history"].append(move)
    state["mrugesh_view"].append(move)

    abbey_view = state["abbey_view"]
    abbey_view.append(move)
    if len(abbey_view) >= 2:
        pair = "".join(abbey_view[-2:])
        state["abbey_play_order"][pair] += 1
