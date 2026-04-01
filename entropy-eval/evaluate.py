import chess
import chess.engine
import math

def extract_fens(filepath):
    fens = []
    with open(filepath, 'r') as f:
        for line in f:
            words = line.split()
            for idx, w in enumerate(words):
                if w.count('/') == 7:
                    # Try to parse as valid FEN
                    # A complete FEN has 6 parts. We attempt combinations.
                    for length in [6, 5, 4, 3, 2, 1]:
                        attempt = " ".join(words[idx:idx+length])
                        try:
                            b = chess.Board(attempt)
                            fens.append(b)
                            break
                        except ValueError:
                            pass
    return fens

def evaluate_moves(engine, board, is_white):
    move_scores = []
    for move in board.legal_moves:
        board.push(move)
        info = engine.analyse(board, chess.engine.Limit(depth=10))
        if "score" in info:
            sc = info["score"].white().score(mate_score=100000)
            move_scores.append((move, sc))
        board.pop()
    
    # Sort: White descending, Black ascending
    move_scores.sort(key=lambda x: x[1], reverse=is_white)
    
    # Keep top 8
    top_k = move_scores[:8]
    
    if not top_k:
        return [], [], 0.0

    # Perspective scores
    perspective_scores = [sc if is_white else -sc for _, sc in top_k]
    max_v = max(perspective_scores)
    
    T = 1.0
    exps = [math.exp((v - max_v) / T) for v in perspective_scores]
    sum_exps = sum(exps)
    probs = [e / sum_exps for e in exps]
    
    # Entropy
    entropy = 0.0
    for p in probs:
        if p > 0:
            entropy -= p * math.log2(p)
            
    return top_k, probs, entropy

def main():
    boards = extract_fens("positions.md")
    
    # Deduplicate FENs
    seen = set()
    unique_boards = []
    for b in boards:
        sfen = b.fen()
        if sfen not in seen:
            seen.add(sfen)
            unique_boards.append(b)
            
    engine = chess.engine.SimpleEngine.popen_uci("./stockfish")
    
    with open("results.md", "w") as f:
        f.write("# Entropy Evaluation Results\n\n")
        
        for i, board in enumerate(unique_boards, 1):
            is_white = board.turn == chess.WHITE
            
            info = engine.analyse(board, chess.engine.Limit(depth=10))
            base_eval = info["score"].white().score(mate_score=100000) if "score" in info else 0
            
            top_k, probs, h_current = evaluate_moves(engine, board, is_white)
            
            # Opponent entropy (null move)
            try:
                board.push(chess.Move.null())
                _, _, h_opponent = evaluate_moves(engine, board, not is_white)
                board.pop()
            except AssertionError:
                # If null move is not pseudo-legal (e.g. in check)
                h_opponent = 0.0
            
            a_p = h_opponent - h_current
            
            f.write(f"## Position {i}\n\n")
            f.write(f"FEN: {board.fen()}\n\n")
            f.write(f"- Stockfish Eval: {base_eval}\n")
            f.write(f"- Side to Move: {'White' if is_white else 'Black'}\n\n")
            f.write("| Move | Score | Probability |\n")
            f.write("| ---- | ----: | ----------: |\n")
            
            for (move, score), p in zip(top_k, probs):
                f.write(f"| {board.san(move)} | {score} | {p:.2f} |\n")
                
            f.write(f"\n- Entropy (Current): {h_current:.3f}\n")
            f.write(f"- Entropy (Opponent): {h_opponent:.3f}\n")
            f.write(f"- Entropy Advantage A(P): {a_p:.3f}\n\n")
            
            f.write("### Quick Notes\n\n")
            f.write(f"Advantage A(P) is {a_p:.3f}. {'Opponent is more restricted.' if a_p > 0 else 'Current player is more restricted.'}\n\n")
            f.write("---\n\n")

        f.write("## Conclusion\n\n")
        f.write("The entropy evaluation offers a quantitative measure of restriction and flexibility. Positions with negative Entropy Advantage indicate that the side to move is highly constrained, characteristic of Zugzwang situations.\n")

    engine.quit()

if __name__ == "__main__":
    main()
