"""Joint intent/slot BiLSTM. PAD is 0; padded slot targets are -100, not O."""
import torch
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence, pad_packed_sequence, pad_sequence


class JointBiLSTM(nn.Module):
    def __init__(self, vocabulary_size, intents=7, tags=17,
                 embedding_dim=128, hidden_size=128, dropout=0.2):
        super().__init__()
        self.embedding = nn.Embedding(vocabulary_size, embedding_dim, padding_idx=0)
        self.dropout = nn.Dropout(dropout)
        self.lstm = nn.LSTM(embedding_dim, hidden_size, batch_first=True,
                            bidirectional=True)
        self.intent_head = nn.Linear(hidden_size * 2, intents)
        self.slot_head = nn.Linear(hidden_size * 2, tags)

    def forward(self, tokens, lengths):
        if torch.any(lengths <= 0):
            raise ValueError('Empty sequences are unsupported')
        embedded = self.dropout(self.embedding(tokens))
        packed = pack_padded_sequence(embedded, lengths.cpu(), batch_first=True,
                                      enforce_sorted=False)
        encoded, (hidden, _) = self.lstm(packed)
        encoded, _ = pad_packed_sequence(encoded, batch_first=True,
                                         total_length=tokens.shape[1])
        summary = torch.cat((hidden[-2], hidden[-1]), dim=1)
        return self.intent_head(self.dropout(summary)), self.slot_head(self.dropout(encoded))


def collate(rows):
    lengths = torch.tensor([len(r['token_ids']) for r in rows], dtype=torch.long)
    if not len(rows) or torch.any(lengths <= 0):
        raise ValueError('Cannot collate empty examples')
    for row in rows:
        if len(row['token_ids']) != len(row['slot_ids']):
            raise ValueError('Token/slot length mismatch')
    return {
        'tokens': pad_sequence([torch.tensor(r['token_ids'], dtype=torch.long) for r in rows],
                               batch_first=True, padding_value=0),
        'slots': pad_sequence([torch.tensor(r['slot_ids'], dtype=torch.long) for r in rows],
                              batch_first=True, padding_value=-100),
        'intents': torch.tensor([r['intent_id'] for r in rows], dtype=torch.long),
        'lengths': lengths, 'rows': rows,
    }


def joint_loss(intent_logits, slot_logits, batch, slot_weight=1.0):
    return (nn.functional.cross_entropy(intent_logits, batch['intents']) +
            slot_weight * nn.functional.cross_entropy(
                slot_logits.reshape(-1, slot_logits.shape[-1]),
                batch['slots'].reshape(-1), ignore_index=-100))
